#include "CairnCharacter.h"

#include "CairnCharacterMovement.h"
#include "CairnFootstepComponent.h"
#include "CairnMovementModel.h"
#include "Camera/CameraTypes.h"
#include "CineCameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/Controller.h"
#include "HAL/IConsoleManager.h"

namespace
{
    TAutoConsoleVariable<float> CVarCameraGait(
        TEXT("cairn.Camera.Gait"), 1.0f,
        TEXT("Strength of first-person gait and grade feedback (0 disables camera motion, 1 is full strength)."));
}

ACairnCharacter::ACairnCharacter(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer.SetDefaultSubobjectClass<UCairnCharacterMovement>(ACharacter::CharacterMovementComponentName))
{
    PrimaryActorTick.bCanEverTick = true;
    bUseControllerRotationYaw = true;
    bUseControllerRotationPitch = false;
    bUseControllerRotationRoll = false;
    GetCapsuleComponent()->InitCapsuleSize(34.0f, 88.0f);
    BaseEyeHeight = 77.0f; // Standing eye is 165 cm above the foot of the capsule.

    CineCamera = CreateDefaultSubobject<UCineCameraComponent>(TEXT("WalkingCamera"));
    CineCamera->SetupAttachment(GetCapsuleComponent());
    CineCamera->SetRelativeLocation(FVector(0.0, 0.0, BaseEyeHeight));
    CineCamera->bUsePawnControlRotation = true;
    CineCamera->bConstrainAspectRatio = false;

    FCameraFilmbackSettings Filmback = CineCamera->Filmback;
    Filmback.SensorWidth = 36.0f;
    Filmback.SensorHeight = 20.25f;
    CineCamera->SetFilmback(Filmback);
    CineCamera->SetCurrentFocalLength(26.0f);
    CineCamera->SetCurrentAperture(8.0f);
    FCameraFocusSettings Focus = CineCamera->FocusSettings;
    Focus.FocusMethod = ECameraFocusMethod::Manual;
    Focus.ManualFocusDistance = 2500.0f;
    CineCamera->SetFocusSettings(Focus);

    Footsteps = CreateDefaultSubobject<UCairnFootstepComponent>(TEXT("Footsteps"));
}

void ACairnCharacter::Move(const FVector2D& Axes)
{
    if (bPhotographyActive || !Controller)
    {
        return;
    }

    const FRotator YawOnly(0.0, Controller->GetControlRotation().Yaw, 0.0);
    const FVector Travel = YawOnly.RotateVector(FVector(Axes.Y, Axes.X, 0.0));
    AddMovementInput(Travel.GetSafeNormal(), static_cast<float>(FMath::Min(Travel.Size(), 1.0)));
}

void ACairnCharacter::Look(const FVector2D& Delta)
{
    if (!bPhotographyActive)
    {
        AddControllerYawInput(static_cast<float>(Delta.X));
        AddControllerPitchInput(static_cast<float>(Delta.Y));
    }
}

void ACairnCharacter::SetPhotographyActive(bool bActive)
{
    bPhotographyActive = bActive;
    if (bActive)
    {
        ConsumeMovementInputVector();
        UCharacterMovementComponent* Movement = GetCharacterMovement();
        if (Movement->IsMovingOnGround())
        {
            Movement->StopMovementImmediately();
        }
        else
        {
            // Keep vertical momentum if the user opens the panel after leaving a ledge.
            Movement->Velocity.X = 0.0;
            Movement->Velocity.Y = 0.0;
        }
    }
}

void ACairnCharacter::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (bPhotographyActive)
    {
        return; // Hold the composition at the exact phase seen when the shutter controls opened.
    }

    UCharacterMovementComponent* Movement = GetCharacterMovement();
    const bool bGrounded = Movement->IsMovingOnGround() && Movement->CurrentFloor.IsWalkableFloor();
    const FVector Normal = bGrounded ? FVector(Movement->CurrentFloor.HitResult.ImpactNormal) : FVector::UpVector;
    const FVector Velocity = Movement->Velocity;
    const double GroundSpeed = bGrounded ? Velocity.Size2D() : 0.0;
    const double Motion = FMath::Clamp(GroundSpeed / Cairn::Movement::LevelSpeedCmPerSecond, 0.0, 1.0);
    const FVector ViewHeading = GetViewRotation().Vector();
    const double ViewGrade = Cairn::Movement::SignedGrade(Normal.X, Normal.Y, Normal.Z, ViewHeading.X, ViewHeading.Y);
    SlopePitchDegrees = Cairn::Movement::Relax(SlopePitchDegrees, 1.35 * ViewGrade * Motion, 4.0, DeltaSeconds);
    GaitWeight = Cairn::Movement::Relax(GaitWeight, Motion, 7.0, DeltaSeconds);
    GaitPhase = Cairn::Movement::AdvanceGait(GaitPhase, GroundSpeed * DeltaSeconds);
}

void ACairnCharacter::CalcCamera(float DeltaSeconds, FMinimalViewInfo& OutResult)
{
    CineCamera->GetCameraView(DeltaSeconds, OutResult);
    const double Strength = FMath::Clamp(CVarCameraGait.GetValueOnGameThread(), 0.0f, 1.0f);
    const FRotator YawOnly(0.0, OutResult.Rotation.Yaw, 0.0);
    const FVector Right = YawOnly.RotateVector(FVector::RightVector);
    OutResult.Location += Right * (0.40 * FMath::Sin(GaitPhase) * GaitWeight * Strength);
    OutResult.Location.Z += 0.65 * FMath::Sin(2.0 * GaitPhase) * GaitWeight * Strength;
    OutResult.Rotation.Pitch += Strength * SlopePitchDegrees;
}
