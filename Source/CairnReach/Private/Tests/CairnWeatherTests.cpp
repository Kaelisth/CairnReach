#include "CairnWeatherModel.h"

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCairnWeatherProfilesTest, "CairnReach.Weather.Profiles",
    EAutomationTestFlags::ApplicationContextMask | EAutomationTestFlags::ProductFilter)

bool FCairnWeatherProfilesTest::RunTest(const FString& Parameters)
{
    const FCairnWeatherState Clear = FCairnWeatherState::ForPreset(ECairnWeatherPreset::Clear);
    TestEqual(TEXT("Clear solar reference in lux"), Clear.SunLux, 120000.f);
    for (int32 I = 0; I <= static_cast<int32>(ECairnWeatherPreset::Squall); ++I)
    {
        const auto State = FCairnWeatherState::ForPreset(static_cast<ECairnWeatherPreset>(I));
        TestTrue(TEXT("Cloud layer is above sea level and has thickness"), State.CloudBaseKm > 0.f && State.CloudDepthKm > 0.f);
        TestTrue(TEXT("Solar energy and temperature are positive"), State.SunLux > 0.f && State.SunKelvin > 0.f);
        TestTrue(TEXT("Surface water channels remain normalized"), State.Puddles >= 0.f && State.Puddles <= State.Wetness && State.Wetness <= 1.f);
    }
    const auto Fog = FCairnWeatherState::ForPreset(ECairnWeatherPreset::ValleyFog);
    const auto Rain = FCairnWeatherState::ForPreset(ECairnWeatherPreset::Rain);
    TestTrue(TEXT("Inversion falls off faster with height than rain"), Fog.FogHeightFalloff > Rain.FogHeightFalloff);
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCairnWeatherContinuityTest, "CairnReach.Weather.Transition",
    EAutomationTestFlags::ApplicationContextMask | EAutomationTestFlags::ProductFilter)

bool FCairnWeatherContinuityTest::RunTest(const FString& Parameters)
{
    FCairnWeatherTransition Slow, Fast;
    Slow.SetTarget(ECairnWeatherPreset::Rain, 8.f);
    Fast.SetTarget(ECairnWeatherPreset::Rain, 8.f);
    Slow.Advance(3.f);
    for (int32 I = 0; I < 24; ++I)
    {
        Fast.Advance(.125f);
    }
    TestEqual(TEXT("Frame subdivision gives same wetness"), Fast.GetCurrent().Wetness, Slow.GetCurrent().Wetness);
    const float Before = Slow.GetCurrent().SunLux;
    Slow.SetTarget(ECairnWeatherPreset::Squall, 2.f);
    TestEqual(TEXT("Retarget preserves current sun"), Slow.GetCurrent().SunLux, Before);
    TestFalse(TEXT("Negative dt cannot rewind"), Slow.Advance(-1.f));
    Slow.Advance(1.f);
    const auto Storm = FCairnWeatherState::ForPreset(ECairnWeatherPreset::Squall);
    TestTrue(TEXT("Mid-transition sun remains within endpoints"), Slow.GetCurrent().SunLux < Before && Slow.GetCurrent().SunLux > Storm.SunLux);
    Slow.Advance(20.f);
    TestEqual(TEXT("Overshoot lands on exact target"), Slow.GetCurrent().SunLux, Storm.SunLux);
    TestFalse(TEXT("Finished transition performs no work"), Slow.Advance(.2f));
    Slow.SetTarget(ECairnWeatherPreset::Clear, 0.f);
    TestEqual(TEXT("Zero seconds applies immediately"), Slow.GetCurrent().SunLux, 120000.f);
    return true;
}
#endif
