#pragma once

#include "GameFramework/CharacterMovementComponent.h"
#include "CairnCharacterMovement.generated.h"

UCLASS()
class CAIRNREACH_API UCairnCharacterMovement : public UCharacterMovementComponent
{
    GENERATED_BODY()

public:
    UCairnCharacterMovement(const FObjectInitializer& ObjectInitializer);

protected:
    virtual void UpdateCharacterStateBeforeMovement(float DeltaSeconds) override;
};
