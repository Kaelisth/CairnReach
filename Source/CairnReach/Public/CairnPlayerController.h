#pragma once

#include "GameFramework/PlayerController.h"
#include "CairnPlayerController.generated.h"

class ACairnCharacter;
class SWidget;
class UEnhancedInputComponent;
class UEnhancedInputLocalPlayerSubsystem;
class UGameViewportClient;
class UInputAction;
class UInputMappingContext;
class ULocalPlayer;
struct FInputActionValue;

UCLASS()
class CAIRNREACH_API ACairnPlayerController : public APlayerController
{
    GENERATED_BODY()

public:
    virtual void SetPlayer(UPlayer* InPlayer) override;
    virtual void SetPawn(APawn* InPawn) override;

protected:
    virtual void SetupInputComponent() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    void CreateWalkingInputs();
    void RefreshWalkingContext();
    void UnbindWalkingInputs();
    void Move(const FInputActionValue& Value);
    void LookWithMouse(const FInputActionValue& Value);
    void LookWithStick(const FInputActionValue& Value);
    void OpenPhotoPanel();
    void ClosePhotoPanel();

    UPROPERTY(Transient)
    TObjectPtr<UInputMappingContext> WalkingContext;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> MoveAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> MouseLookAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> StickLookAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> PhotoAction;

    TWeakObjectPtr<UEnhancedInputComponent> BoundInput;
    TArray<uint32> BindingHandles;
    TWeakObjectPtr<UEnhancedInputLocalPlayerSubsystem> InstalledSubsystem;
    TWeakObjectPtr<ULocalPlayer> PhotoPlayer;
    TWeakObjectPtr<UGameViewportClient> PhotoViewport;
    TWeakObjectPtr<ACairnCharacter> PhotoSubject;
    TSharedPtr<SWidget> PhotoPanel;
};
