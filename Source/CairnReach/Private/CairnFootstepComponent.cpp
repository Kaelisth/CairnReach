#include "CairnFootstepComponent.h"

#include "CollisionQueryParams.h"
#include "Components/CapsuleComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

UCairnFootstepComponent::UCairnFootstepComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickGroup = TG_PostPhysics;

    const TCHAR* Names[] = {
        TEXT("Gravel"), TEXT("WetMud"), TEXT("Grass"), TEXT("ShallowWater"),
        TEXT("Wood"), TEXT("Snow"), TEXT("Rock"), TEXT("PineLitter")
    };
    for (int32 Index = 0; Index < UE_ARRAY_COUNT(Names); ++Index)
    {
        FCairnFootstepSet& Set = SurfaceSounds.Add(static_cast<EPhysicalSurface>(SurfaceType1 + Index));
        for (int32 Take = 1; Take <= 2; ++Take)
        {
            const FString AssetName = FString::Printf(TEXT("SW_%s_%02d"), Names[Index], Take);
            const FString Path = FString::Printf(TEXT("/Game/Cairn/Audio/Footsteps/%s/%s.%s"),
                Names[Index], *AssetName, *AssetName);
            Set.Variations.Emplace(FSoftObjectPath(Path));
        }
    }

    StepAttenuation = CreateDefaultSubobject<USoundAttenuation>(TEXT("StepAttenuation"));
    FSoundAttenuationSettings& Settings = StepAttenuation->Attenuation;
    Settings.bAttenuate = true;
    Settings.bSpatialize = true;
    Settings.AttenuationShape = EAttenuationShape::Sphere;
    Settings.AttenuationShapeExtents = FVector(180.0, 0.0, 0.0);
    Settings.FalloffDistance = 1300.0f;
}

bool UCairnFootstepComponent::AssignCairnSurface(UPhysicalMaterial* Material, int32 Slot)
{
    if (!IsValid(Material) || Slot < 1 || Slot > 8)
    {
        return false;
    }
    const EPhysicalSurface Surface = static_cast<EPhysicalSurface>(Slot);
    if (Material->SurfaceType != Surface)
    {
#if WITH_EDITOR
        Material->Modify();
#endif
        Material->SurfaceType = Surface;
#if WITH_EDITOR
        Material->PostEditChange();
        Material->MarkPackageDirty();
#endif
    }
    return true;
}

void UCairnFootstepComponent::BeginPlay()
{
    Super::BeginPlay();
    ACharacter* Character = Cast<ACharacter>(GetOwner());
    if (!Character || GetWorld()->GetNetMode() == NM_DedicatedServer)
    {
        SetComponentTickEnabled(false);
        return;
    }
    Walker = Character;
    PreviousLocation = Character->GetActorLocation();
    VariationRandom.Initialize(static_cast<int32>(GetUniqueID()));
    AddTickPrerequisiteComponent(Character->GetCharacterMovement());

    TArray<FSoftObjectPath> Paths;
    for (const auto& Pair : SurfaceSounds)
    {
        for (const TSoftObjectPtr<USoundBase>& Sound : Pair.Value.Variations)
        {
            const FSoftObjectPath& Path = Sound.ToSoftObjectPath();
            if (!Path.IsNull() && (Sound.IsValid() || FPackageName::DoesPackageExist(Path.GetLongPackageName())))
            {
                Paths.AddUnique(Path);
            }
        }
    }
    if (!Paths.IsEmpty())
    {
        // Retain the handle throughout play. Selection below only reads already-resident assets.
        LoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Paths));
    }
}

void UCairnFootstepComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    ACharacter* Character = Walker.Get();
    if (!Character)
    {
        return;
    }

    const UCharacterMovementComponent* Movement = Character->GetCharacterMovement();
    const FVector Here = Character->GetActorLocation();
    const bool bGrounded = Movement->IsMovingOnGround() && Movement->CurrentFloor.IsWalkableFloor();
    // Subtract the base's translation/rotation, including on lifts and floating timber.
    UPrimitiveComponent* Base = Character->GetMovementBase();
    const FVector PreviousOnBase = Base && Base == PreviousBase.Get()
        ? Base->GetComponentTransform().TransformPosition(PreviousBaseLocalLocation) : PreviousLocation;
    const FVector Travel = Here - PreviousOnBase;
    PreviousBase = Base;
    if (Base)
    {
        PreviousBaseLocalLocation = Base->GetComponentTransform().InverseTransformPosition(Here);
    }
    PreviousLocation = Here;
    const bool bContinuousGround = bGrounded && FMath::Abs(Travel.Z) <= Character->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    if (Cadence.Advance(Travel.Size2D(), bContinuousGround, DeltaTime) && LoadHandle.IsValid() && LoadHandle->HasLoadCompleted())
    {
        PlayStep(*Character);
    }
}

void UCairnFootstepComponent::PlayStep(ACharacter& Character)
{
    const UCapsuleComponent* Capsule = Character.GetCapsuleComponent();
    const UCharacterMovementComponent* Movement = Character.GetCharacterMovement();
    bRightFoot = !bRightFoot;
    const FVector Start = Capsule->GetComponentLocation() + Character.GetActorRightVector() * (bRightFoot ? 9.0 : -9.0);
    const FVector End = Start - FVector::UpVector * (Capsule->GetScaledCapsuleHalfHeight() + Movement->MaxStepHeight + 12.0);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(CairnFootsteps), true, &Character);
    Query.bReturnPhysicalMaterial = true;

    // A complex trace resolves Landscape layers and per-face mesh materials. Simple collision can carry
    // a separate physical-material override, especially on modular stairs and timber walkways.
    FHitResult Hit;
    bool bHit = GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Query);
    EPhysicalSurface Surface = UPhysicalMaterial::DetermineSurfaceType(Hit.PhysMaterial.Get());
    if (Surface == SurfaceType_Default)
    {
        Query.bTraceComplex = false;
        FHitResult Simple;
        if (GetWorld()->LineTraceSingleByChannel(Simple, Start, End, ECC_Visibility, Query))
        {
            Hit = Simple;
            bHit = true;
            Surface = UPhysicalMaterial::DetermineSurfaceType(Hit.PhysMaterial.Get());
        }
    }
    if (!bHit)
    {
        Hit = Movement->CurrentFloor.HitResult;
        Surface = UPhysicalMaterial::DetermineSurfaceType(Hit.PhysMaterial.Get());
    }
    if (Surface == SurfaceType_Default)
    {
        Surface = UntypedGroundSurface.GetValue();
    }
    if (USoundBase* Sound = PickLoadedSound(Surface))
    {
        UGameplayStatics::PlaySoundAtLocation(this, Sound, Hit.ImpactPoint, FRotator::ZeroRotator, 0.75f,
            VariationRandom.FRandRange(0.985f, 1.015f), 0.0f, StepAttenuation, nullptr, &Character);
    }
}

USoundBase* UCairnFootstepComponent::PickLoadedSound(EPhysicalSurface Surface)
{
    const FCairnFootstepSet* Set = SurfaceSounds.Find(Surface);
    if (!Set)
    {
        return nullptr;
    }
    TArray<USoundBase*, TInlineAllocator<4>> Available;
    for (const TSoftObjectPtr<USoundBase>& Candidate : Set->Variations)
    {
        if (USoundBase* Sound = Candidate.Get())
        {
            Available.AddUnique(Sound);
        }
    }
    TWeakObjectPtr<USoundBase>& PreviousSound = LastPlayed.FindOrAdd(Surface);
    const int32 PreviousIndex = Available.IndexOfByKey(PreviousSound.Get());
    const int32 Index = Cairn::Footsteps::SelectVariation(Available.Num(), PreviousIndex, VariationRandom.GetUnsignedInt());
    if (Index == INDEX_NONE)
    {
        return nullptr;
    }
    PreviousSound = Available[Index];
    return Available[Index];
}

void UCairnFootstepComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (LoadHandle.IsValid())
    {
        LoadHandle->ReleaseHandle();
        LoadHandle.Reset();
    }
    Super::EndPlay(EndPlayReason);
}
