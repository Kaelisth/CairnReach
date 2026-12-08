#include "CairnPlayerController.h"

#include "CairnCharacter.h"
#include "CairnPhotoPanel.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputAction.h"
#include "InputActionValue.h"
#include "InputCoreTypes.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Widgets/SWidget.h"

void ACairnPlayerController::CreateWalkingInputs()
{
    WalkingContext = NewObject<UInputMappingContext>(this);
    MoveAction = NewObject<UInputAction>(this);
    MoveAction->ValueType = EInputActionValueType::Axis2D;
    MoveAction->AccumulationBehavior = EInputActionAccumulationBehavior::Cumulative;

    WalkingContext->MapKey(MoveAction, EKeys::D);
    WalkingContext->MapKey(MoveAction, EKeys::A).Modifiers.Add(NewObject<UInputModifierNegate>(WalkingContext));
    WalkingContext->MapKey(MoveAction, EKeys::W).Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(WalkingContext));
    FEnhancedActionKeyMapping& Backward = WalkingContext->MapKey(MoveAction, EKeys::S);
    Backward.Modifiers.Add(NewObject<UInputModifierNegate>(WalkingContext));
    Backward.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(WalkingContext));
    WalkingContext->MapKey(MoveAction, EKeys::Gamepad_Left2D).Modifiers.Add(NewObject<UInputModifierDeadZone>(WalkingContext));

    MouseLookAction = NewObject<UInputAction>(this);
    MouseLookAction->ValueType = EInputActionValueType::Axis2D;
    WalkingContext->MapKey(MouseLookAction, EKeys::Mouse2D);
    StickLookAction = NewObject<UInputAction>(this);
    StickLookAction->ValueType = EInputActionValueType::Axis2D;
    WalkingContext->MapKey(StickLookAction, EKeys::Gamepad_Right2D).Modifiers.Add(NewObject<UInputModifierDeadZone>(WalkingContext));

    PhotoAction = NewObject<UInputAction>(this);
    PhotoAction->ValueType = EInputActionValueType::Boolean;
    WalkingContext->MapKey(PhotoAction, EKeys::P);
    WalkingContext->MapKey(PhotoAction, EKeys::Gamepad_Special_Right);
}

void ACairnPlayerController::SetPlayer(UPlayer* InPlayer)
{
    if (Player != InPlayer)
    {
        ClosePhotoPanel();
        UnbindWalkingInputs();
    }
    Super::SetPlayer(InPlayer);
}

void ACairnPlayerController::SetupInputComponent()
{
    Super::SetupInputComponent();
    UEnhancedInputComponent* Enhanced = CastChecked<UEnhancedInputComponent>(InputComponent);
    if (BoundInput.Get() != Enhanced)
    {
        UnbindWalkingInputs();
        if (!WalkingContext)
        {
            CreateWalkingInputs();
        }

        BoundInput = Enhanced;
        BindingHandles.Add(Enhanced->BindAction(MoveAction, ETriggerEvent::Triggered, this, &ThisClass::Move).GetHandle());
        BindingHandles.Add(Enhanced->BindAction(MouseLookAction, ETriggerEvent::Triggered, this, &ThisClass::LookWithMouse).GetHandle());
        BindingHandles.Add(Enhanced->BindAction(StickLookAction, ETriggerEvent::Triggered, this, &ThisClass::LookWithStick).GetHandle());
        BindingHandles.Add(Enhanced->BindAction(PhotoAction, ETriggerEvent::Started, this, &ThisClass::OpenPhotoPanel).GetHandle());
    }
    RefreshWalkingContext();
}

void ACairnPlayerController::SetPawn(APawn* InPawn)
{
    if (GetPawn() != InPawn)
    {
        ClosePhotoPanel();
    }
    Super::SetPawn(InPawn);
    RefreshWalkingContext();
}

void ACairnPlayerController::RefreshWalkingContext()
{
    UEnhancedInputLocalPlayerSubsystem* Desired = nullptr;
    if (BoundInput.IsValid() && IsValid(Cast<ACairnCharacter>(GetPawn())))
    {
        Desired = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer());
    }
    if (InstalledSubsystem.Get() == Desired)
    {
        return;
    }
    if (UEnhancedInputLocalPlayerSubsystem* Previous = InstalledSubsystem.Get())
    {
        Previous->RemoveMappingContext(WalkingContext);
    }
    InstalledSubsystem = Desired;
    if (Desired)
    {
        Desired->AddMappingContext(WalkingContext, 0);
    }
}

void ACairnPlayerController::UnbindWalkingInputs()
{
    if (UEnhancedInputComponent* Enhanced = BoundInput.Get())
    {
        for (const uint32 Handle : BindingHandles)
        {
            Enhanced->RemoveBindingByHandle(Handle);
        }
    }
    BindingHandles.Reset();
    BoundInput.Reset();
    RefreshWalkingContext();
}

void ACairnPlayerController::Move(const FInputActionValue& Value)
{
    if (ACairnCharacter* Character = Cast<ACairnCharacter>(GetPawn()); Character && !IsMoveInputIgnored())
    {
        Character->Move(Value.Get<FVector2D>());
    }
}

void ACairnPlayerController::LookWithMouse(const FInputActionValue& Value)
{
    if (ACairnCharacter* Character = Cast<ACairnCharacter>(GetPawn()); Character && !IsLookInputIgnored())
    {
        // SceneViewport supplies a displacement with +Y upwards.
        constexpr double DegreesPerCount = 0.13;
        Character->Look(Value.Get<FVector2D>() * DegreesPerCount);
    }
}

void ACairnPlayerController::LookWithStick(const FInputActionValue& Value)
{
    if (ACairnCharacter* Character = Cast<ACairnCharacter>(GetPawn()); Character && !IsLookInputIgnored())
    {
        constexpr double DegreesPerSecond = 90.0;
        Character->Look(Value.Get<FVector2D>() * (DegreesPerSecond * FMath::Min(GetWorld()->GetDeltaSeconds(), 0.1f)));
    }
}

void ACairnPlayerController::OpenPhotoPanel()
{
    ULocalPlayer* LocalPlayer = GetLocalPlayer();
    ACairnCharacter* Character = Cast<ACairnCharacter>(GetPawn());
    if (PhotoPanel.IsValid() || !LocalPlayer || !LocalPlayer->ViewportClient || !Character)
    {
        return;
    }

    PhotoPlayer = LocalPlayer;
    PhotoViewport = LocalPlayer->ViewportClient;
    PhotoSubject = Character;
    TWeakObjectPtr<ACairnPlayerController> WeakThis(this);
    PhotoPanel = MakeCairnPhotoPanel(this, [WeakThis]()
    {
        if (ACairnPlayerController* Owner = WeakThis.Get())
        {
            Owner->ClosePhotoPanel();
        }
    });
    LocalPlayer->ViewportClient->AddViewportWidgetForPlayer(LocalPlayer, PhotoPanel.ToSharedRef(), 10);
    Character->SetPhotographyActive(true);
    SetIgnoreMoveInput(true);
    SetIgnoreLookInput(true);
    FlushPressedKeys();
    bShowMouseCursor = true;
    FInputModeUIOnly Mode;
    Mode.SetWidgetToFocus(PhotoPanel);
    Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
    SetInputMode(Mode);
}

void ACairnPlayerController::ClosePhotoPanel()
{
    if (!PhotoPanel.IsValid())
    {
        return;
    }
    RestoreCairnPhotoPanel(PhotoPanel.ToSharedRef());
    if (UGameViewportClient* Viewport = PhotoViewport.Get())
    {
        Viewport->RemoveViewportWidgetForPlayer(PhotoPlayer.Get(), PhotoPanel.ToSharedRef());
    }
    PhotoPanel.Reset();
    if (ACairnCharacter* Subject = PhotoSubject.Get())
    {
        Subject->SetPhotographyActive(false);
    }
    SetIgnoreMoveInput(false);
    SetIgnoreLookInput(false);
    bShowMouseCursor = false;
    if (ULocalPlayer* LocalPlayer = PhotoPlayer.Get(); LocalPlayer && LocalPlayer->PlayerController == this)
    {
        FlushPressedKeys();
        SetInputMode(FInputModeGameOnly());
    }
    PhotoPlayer.Reset();
    PhotoViewport.Reset();
    PhotoSubject.Reset();
}

void ACairnPlayerController::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    ClosePhotoPanel();
    UnbindWalkingInputs();
    Super::EndPlay(EndPlayReason);
}
