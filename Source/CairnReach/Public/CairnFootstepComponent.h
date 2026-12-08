#pragma once

#include "CairnFootstepModel.h"
#include "Components/ActorComponent.h"
#include "Math/RandomStream.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "UObject/SoftObjectPtr.h"
#include "CairnFootstepComponent.generated.h"

class ACharacter;
class UPrimitiveComponent;
class USoundAttenuation;
class USoundBase;
struct FStreamableHandle;

USTRUCT(BlueprintType)
struct CAIRNREACH_API FCairnFootstepSet
{
    GENERATED_BODY()

    // Each entry can be a Sound Wave or a MetaSound Source. Mono takes provide a point source.
    UPROPERTY(EditAnywhere, Category = "Footsteps")
    TArray<TSoftObjectPtr<USoundBase>> Variations;
};

UCLASS(ClassGroup=(Audio), meta=(BlueprintSpawnableComponent))
class CAIRNREACH_API UCairnFootstepComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UCairnFootstepComponent();

    UFUNCTION(BlueprintCallable, Category = "Cairn|Audio")
    static bool AssignCairnSurface(UPhysicalMaterial* Material, int32 Slot);

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

    UPROPERTY(EditAnywhere, Category = "Footsteps")
    TMap<TEnumAsByte<EPhysicalSurface>, FCairnFootstepSet> SurfaceSounds;

    // Material assigned to unpainted template terrain until the author supplies per-layer physical materials.
    UPROPERTY(EditAnywhere, Category = "Footsteps")
    TEnumAsByte<EPhysicalSurface> UntypedGroundSurface = SurfaceType7;

private:
    void PlayStep(ACharacter& Character);
    USoundBase* PickLoadedSound(EPhysicalSurface Surface);

    UPROPERTY(Transient)
    TObjectPtr<USoundAttenuation> StepAttenuation;

    TWeakObjectPtr<ACharacter> Walker;
    TSharedPtr<FStreamableHandle> LoadHandle;
    TMap<TEnumAsByte<EPhysicalSurface>, TWeakObjectPtr<USoundBase>> LastPlayed;
    Cairn::Footsteps::FDistanceCadence Cadence;
    FRandomStream VariationRandom;
    FVector PreviousLocation = FVector::ZeroVector;
    TWeakObjectPtr<UPrimitiveComponent> PreviousBase;
    FVector PreviousBaseLocalLocation = FVector::ZeroVector;
    bool bRightFoot = false;
};
