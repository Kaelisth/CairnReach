#include "CairnPhotoPanel.h"

#include "CairnWeatherSubsystem.h"
#include "CineCameraComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "UnrealClient.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SSpinBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SUniformGridPanel.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
class SCairnPhotoPanel final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SCairnPhotoPanel) {}
        SLATE_ARGUMENT(APlayerController*, Owner)
        SLATE_ARGUMENT(TFunction<void()>, Close)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        ClosePanel = Args._Close;
        APlayerController* PC = Args._Owner;
        APawn* Pawn = PC ? PC->GetPawn() : nullptr;
        SetVisibility(EVisibility::Visible);
        ViewportClient = PC && PC->GetWorld() ? PC->GetWorld()->GetGameViewport() : nullptr;
        Camera = Pawn ? Pawn->FindComponentByClass<UCineCameraComponent>() : nullptr;
        Weather = PC && PC->GetWorld() ? PC->GetWorld()->GetSubsystem<UCairnWeatherSubsystem>() : nullptr;

        TSharedRef<SVerticalBox> Controls = SNew(SVerticalBox);
        Controls->AddSlot().AutoHeight().Padding(0, 0, 0, 8)
        [ SNew(STextBlock).Text(FText::FromString(TEXT("峡湾摄影"))) ];

        if (UCineCameraComponent* C = Camera.Get())
        {
            SavedFocal = C->CurrentFocalLength;
            SavedAperture = C->CurrentAperture;
            SavedFocus = C->FocusSettings;
            const FPostProcessSettings& PP = C->PostProcessSettings;
            SavedEV = PP.AutoExposureBias;
            SavedShutter = PP.CameraShutterSpeed;
            SavedBlur = PP.MotionBlurAmount;
            SavedFPS = PP.MotionBlurTargetFPS;
            HadEV = PP.bOverride_AutoExposureBias;
            HadShutter = PP.bOverride_CameraShutterSpeed;
            HadBlur = PP.bOverride_MotionBlurAmount;
            HadFPS = PP.bOverride_MotionBlurTargetFPS;

            Number(Controls, TEXT("焦距 (mm)"), C->LensSettings.MinFocalLength, C->LensSettings.MaxFocalLength, .5f,
                [this] { return Camera.IsValid() ? Camera->CurrentFocalLength : SavedFocal; },
                [this](float V) { if (Camera.IsValid()) Camera->SetCurrentFocalLength(V); });
            Number(Controls, TEXT("光圈 (f/)"), C->LensSettings.MinFStop, C->LensSettings.MaxFStop, .1f,
                [this] { return Camera.IsValid() ? Camera->CurrentAperture : SavedAperture; },
                [this](float V) { if (Camera.IsValid()) Camera->SetCurrentAperture(V); });
            Number(Controls, TEXT("对焦距离 (m)"), .2f, 2000.f, .1f,
                [this] { return Camera.IsValid() ? Camera->FocusSettings.ManualFocusDistance * .01f : 0.f; },
                [this](float V)
                {
                    if (UCineCameraComponent* Lens = Camera.Get())
                    {
                        FCameraFocusSettings Focus = Lens->FocusSettings;
                        Focus.FocusMethod = ECameraFocusMethod::Manual;
                        Focus.ManualFocusDistance = V * 100.f;
                        Lens->SetFocusSettings(Focus);
                    }
                });
            Number(Controls, TEXT("曝光补偿 (EV)"), -5.f, 5.f, .1f,
                [this] { return Camera.IsValid() ? Camera->PostProcessSettings.AutoExposureBias : 0.f; },
                [this](float V)
                {
                    if (Camera.IsValid())
                    {
                        Camera->PostProcessSettings.bOverride_AutoExposureBias = true;
                        Camera->PostProcessSettings.AutoExposureBias = V;
                    }
                });
            Number(Controls, TEXT("快门 (1/s)"), 24.f, 2000.f, 1.f,
                [this] { return Camera.IsValid() ? Camera->PostProcessSettings.CameraShutterSpeed : 60.f; },
                [this](float V)
                {
                    if (!Camera.IsValid()) return;
                    FPostProcessSettings& Settings = Camera->PostProcessSettings;
                    Settings.bOverride_CameraShutterSpeed = true;
                    Settings.CameraShutterSpeed = V;
                    // 1/48 s is a half-frame exposure at the fixed 24 fps reference rate.
                    Settings.bOverride_MotionBlurTargetFPS = true;
                    Settings.MotionBlurTargetFPS = 24;
                    Settings.bOverride_MotionBlurAmount = true;
                    Settings.MotionBlurAmount = FMath::Clamp(24.f / V, 0.f, 1.f);
                });
        }

        if (Weather.IsValid())
        {
            Number(Controls, TEXT("太阳高度 (°)"), -6.f, 90.f, .5f,
                [this] { return Weather.IsValid() ? Weather->GetSolarElevation() : 0.f; },
                [this](float V) { if (Weather.IsValid()) Weather->SetSolarElevation(V); });
            const TCHAR* Labels[] = { TEXT("晴"), TEXT("高空薄云"), TEXT("谷雾"), TEXT("阴"), TEXT("雨"), TEXT("骤雨") };
            const ECairnWeatherPreset Presets[] = { ECairnWeatherPreset::Clear, ECairnWeatherPreset::HighCloud,
                ECairnWeatherPreset::ValleyFog, ECairnWeatherPreset::Overcast, ECairnWeatherPreset::Rain, ECairnWeatherPreset::Squall };
            TSharedRef<SUniformGridPanel> Grid = SNew(SUniformGridPanel).SlotPadding(FMargin(1.f));
            for (int32 I = 0; I < UE_ARRAY_COUNT(Presets); ++I)
            {
                const ECairnWeatherPreset Preset = Presets[I];
                const FString Label(Labels[I]);
                Grid->AddSlot(I % 3, I / 3)
                [
                    SNew(SButton).HAlign(HAlign_Center)
                    .Text_Lambda([this, Label, Preset]
                    {
                        return FText::FromString(Weather.IsValid() && Weather->GetTargetPreset() == Preset ? FString(TEXT("● ")) + Label : Label);
                    })
                    .OnClicked_Lambda([this, Preset]
                    {
                        if (Weather.IsValid()) Weather->SetWeather(Preset);
                        return FReply::Handled();
                    })
                ];
            }
            Controls->AddSlot().AutoHeight().Padding(0, 8)[Grid];
        }
        Controls->AddSlot().AutoHeight()[SNew(SButton).Text(FText::FromString(TEXT("保存照片（隐藏界面）")))
            .OnClicked_Lambda([this]
            {
                UGameViewportClient* Client = ViewportClient.Get();
                if (Client && Client->Viewport && !FScreenshotRequest::IsScreenshotRequested())
                {
                    FScreenshotRequest::RequestScreenshot(FString(), false, true, Client->Viewport->GetSceneHDREnabled());
                }
                return FReply::Handled();
            })];
        Controls->AddSlot().AutoHeight().Padding(0, 4, 0, 0)[SNew(SButton).Text(FText::FromString(TEXT("返回漫游  ·  Esc")))
            .OnClicked(this, &SCairnPhotoPanel::Close)];
        ChildSlot.HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(18.f)
        [ SNew(SBox).WidthOverride(296.f)[SNew(SBorder).Padding(12.f)[SNew(SScrollBox) + SScrollBox::Slot()[Controls]]] ];
    }

    virtual ~SCairnPhotoPanel() override
    {
        RestoreCamera();
    }

    void RestoreCamera()
    {
        if (UCineCameraComponent* C = Camera.Get())
        {
            C->SetCurrentFocalLength(SavedFocal);
            C->SetCurrentAperture(SavedAperture);
            C->SetFocusSettings(SavedFocus);
            FPostProcessSettings& PP = C->PostProcessSettings;
            PP.AutoExposureBias = SavedEV;
            PP.CameraShutterSpeed = SavedShutter;
            PP.MotionBlurAmount = SavedBlur;
            PP.MotionBlurTargetFPS = SavedFPS;
            PP.bOverride_AutoExposureBias = HadEV;
            PP.bOverride_CameraShutterSpeed = HadShutter;
            PP.bOverride_MotionBlurAmount = HadBlur;
            PP.bOverride_MotionBlurTargetFPS = HadFPS;
        }
        // Slate can retain the focus path until the current input event unwinds.
        // Late spin-box commits and the destructor must leave the next session alone.
        ClosePanel.Reset();
        Camera.Reset();
        Weather.Reset();
        ViewportClient.Reset();
    }

    virtual FReply OnMouseButtonDown(const FGeometry&, const FPointerEvent&) override
    {
        // Clicking the scenery keeps UI-only keyboard shortcuts routed to the panel.
        return FReply::Handled().SetUserFocus(AsShared(), EFocusCause::Mouse);
    }

    virtual bool SupportsKeyboardFocus() const override { return true; }
    virtual FReply OnPreviewKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override
    {
        const FKey Key = Event.GetKey();
        if (Key == EKeys::Escape || Key == EKeys::P || Key == EKeys::Gamepad_Special_Right)
        {
            return Event.IsRepeat() ? FReply::Handled() : Close();
        }
        return SCompoundWidget::OnPreviewKeyDown(Geometry, Event);
    }

private:
    FReply Close()
    {
        TFunction<void()> ReturnToPlayer = MoveTemp(ClosePanel);
        RestoreCamera();
        if (ReturnToPlayer)
        {
            ReturnToPlayer();
        }
        return FReply::Handled();
    }

    static void Number(TSharedRef<SVerticalBox> Box, const TCHAR* Label, float Min, float Max, float Step,
                       TFunction<float()> Read, TFunction<void(float)> Write)
    {
        Box->AddSlot().AutoHeight().Padding(0, 2)
        [ SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
            [ SNew(STextBlock).Text(FText::FromString(Label)) ]
            + SHorizontalBox::Slot().AutoWidth()
            [ SNew(SBox).WidthOverride(90.f)
                [ SNew(SSpinBox<float>).MinValue(Min).MaxValue(Max).Delta(Step).MaxFractionalDigits(2)
                  .Value_Lambda([Read] { return Read(); })
                  .OnValueChanged_Lambda([Write](float V) { Write(V); }) ] ]
        ];
    }

    TFunction<void()> ClosePanel;
    TWeakObjectPtr<UGameViewportClient> ViewportClient;
    TWeakObjectPtr<UCineCameraComponent> Camera;
    TWeakObjectPtr<UCairnWeatherSubsystem> Weather;
    FCameraFocusSettings SavedFocus;
    float SavedFocal = 0.f, SavedAperture = 0.f, SavedEV = 0.f, SavedShutter = 60.f, SavedBlur = 0.f;
    int32 SavedFPS = 0;
    bool HadEV = false, HadShutter = false, HadBlur = false, HadFPS = false;
};
}

TSharedRef<SWidget> MakeCairnPhotoPanel(APlayerController* Owner, TFunction<void()> Close)
{
    return SNew(SCairnPhotoPanel).Owner(Owner).Close(MoveTemp(Close));
}

void RestoreCairnPhotoPanel(const TSharedRef<SWidget>& Panel)
{
    StaticCastSharedRef<SCairnPhotoPanel>(Panel)->RestoreCamera();
}
