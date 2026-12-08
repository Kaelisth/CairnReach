#pragma once

#include "GameFramework/GameModeBase.h"
#include "CairnGameMode.generated.h"

UCLASS()
class CAIRNREACH_API ACairnGameMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    ACairnGameMode();
    virtual AActor* ChoosePlayerStart_Implementation(AController* Player) override;
};
