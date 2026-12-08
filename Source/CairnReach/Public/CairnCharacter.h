#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "CairnCharacter.generated.h"

class UCairnFootstepComponent;
class UCineCameraComponent;
struct FMinimalViewInfo;

UCLASS()
class CAIRNREACH_API ACairnCharacter : public ACharacter
{
    GENERATED_BODY()

public:
    ACairnCharacter(const FObjectInitializer& ObjectInitializer);

    // Move uses right/forward axes. Look accepts yaw/pitch deltas in degrees, with positive pitch looking up.
    void Move(const FVector2D& Axes);
    void Look(const FVector2D& Delta);
    void SetPhotographyActive(bool bActive);
    UCineCameraComponent* GetCineCamera() const { return CineCamera.Get(); }

    virtual void Tick(float DeltaSeconds) override;
    virtual void CalcCamera(float DeltaSeconds, FMinimalViewInfo& OutResult) override;

private:
    UPROPERTY(VisibleAnywhere, Category = "Cairn|Camera")
    TObjectPtr<UCineCameraComponent> CineCamera;

    UPROPERTY(VisibleAnywhere, Category = "Cairn|Audio")
    TObjectPtr<UCairnFootstepComponent> Footsteps;

    bool bPhotographyActive = false;
    double GaitPhase = 0.0;
    double GaitWeight = 0.0;
    double SlopePitchDegrees = 0.0;
};
