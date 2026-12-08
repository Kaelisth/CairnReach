#include "CairnGameMode.h"

#include "CairnCharacter.h"
#include "CairnPlayerController.h"
#include "Engine/PlayerStartPIE.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerStart.h"

ACairnGameMode::ACairnGameMode()
{
    DefaultPawnClass = ACairnCharacter::StaticClass();
    PlayerControllerClass = ACairnPlayerController::StaticClass();
    // The engine's base HUD draws no gameplay overlay. The photo panel is owned by the local player.
}

AActor* ACairnGameMode::ChoosePlayerStart_Implementation(AController* Player)
{
    AActor* DefaultStart = Super::ChoosePlayerStart_Implementation(Player);
    if (DefaultStart && DefaultStart->IsA<APlayerStartPIE>())
    {
        return DefaultStart; // Preserve Play From Here when artists inspect the valley in PIE.
    }

    static const FName Trailhead(TEXT("Cairn.Start"));
    UClass* PawnClass = GetDefaultPawnClassForController(Player);
    APawn* PawnToFit = PawnClass ? PawnClass->GetDefaultObject<APawn>() : nullptr;
    for (TActorIterator<APlayerStart> It(GetWorld()); It; ++It)
    {
        if (It->PlayerStartTag == Trailhead && PawnToFit &&
            !GetWorld()->EncroachingBlockingGeometry(PawnToFit, It->GetActorLocation(), It->GetActorRotation()))
        {
            return *It;
        }
    }
    return DefaultStart;
}
