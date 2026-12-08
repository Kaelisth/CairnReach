#include "CairnCharacterMovement.h"

#include "CairnMovementModel.h"

UCairnCharacterMovement::UCairnCharacterMovement(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer)
{
    MaxWalkSpeed = static_cast<float>(Cairn::Movement::LevelSpeedCmPerSecond);
    MaxAcceleration = 320.0f;
    GroundFriction = 5.0f;
    bUseSeparateBrakingFriction = true;
    BrakingFriction = 0.0f;
    BrakingDecelerationWalking = 410.0f;
    SetWalkableFloorAngle(44.0f);
    MaxStepHeight = 32.0f;
    bOrientRotationToMovement = false;
}

void UCairnCharacterMovement::UpdateCharacterStateBeforeMovement(float DeltaSeconds)
{
    Super::UpdateCharacterStateBeforeMovement(DeltaSeconds);
    const bool bOnFloor = IsMovingOnGround() && CurrentFloor.IsWalkableFloor();
    const FVector Normal = bOnFloor ? FVector(CurrentFloor.HitResult.ImpactNormal) : FVector::UpVector;
    const FVector Heading = Acceleration.IsNearlyZero() ? Velocity : Acceleration;
    const double Grade = Cairn::Movement::SignedGrade(Normal.X, Normal.Y, Normal.Z, Heading.X, Heading.Y);
    MaxWalkSpeed = static_cast<float>(Cairn::Movement::Relax(
        MaxWalkSpeed, Cairn::Movement::GroundSpeedLimit(Grade), 6.0, DeltaSeconds));
}
