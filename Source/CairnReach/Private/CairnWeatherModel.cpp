#include "CairnWeatherModel.h"

FCairnWeatherState FCairnWeatherState::ForPreset(ECairnWeatherPreset Preset)
{
    // Cloud base is altitude above sea level. A shallow inversion distinguishes valley fog
    // from rain, which has a deeper mixed layer and a stronger direct-light extinction.
    switch (Preset)
    {
    case ECairnWeatherPreset::HighCloud:
        return {95000.f, 6100.f, .004f, .18f, .0048f, 7.2f, .45f, .06f, .00f, 3.5f, .18f, .00f};
    case ECairnWeatherPreset::ValleyFog:
        return {37000.f, 5850.f, .065f, 1.6f, .0065f, 3.6f, .20f, .62f, .09f, 1.2f, .08f, .00f};
    case ECairnWeatherPreset::Overcast:
        return {14500.f, 6750.f, .012f, .23f, .0080f, 1.6f, 1.7f, .26f, .04f, 5.5f, .38f, .00f};
    case ECairnWeatherPreset::Rain:
        return {6800.f, 7100.f, .031f, .28f, .0110f, .92f, 2.0f, .84f, .46f, 7.0f, .59f, .60f};
    case ECairnWeatherPreset::Squall:
        return {2900.f, 7350.f, .052f, .24f, .0150f, .68f, 2.85f, .98f, .78f, 14.0f, .92f, 1.00f};
    default:
        return {120000.f, 5650.f, .002f, .31f, .003996f, 3.6f, .10f, .08f, .00f, 2.0f, .12f, .00f};
    }
}

FCairnWeatherState FCairnWeatherState::Interpolate(const FCairnWeatherState& From, const FCairnWeatherState& To, float Alpha)
{
    auto Blend = [Alpha](float A, float B) { return FMath::Lerp(A, B, Alpha); };
    return {
        Blend(From.SunLux, To.SunLux), Blend(From.SunKelvin, To.SunKelvin),
        Blend(From.FogDensity, To.FogDensity), Blend(From.FogHeightFalloff, To.FogHeightFalloff),
        Blend(From.MieScale, To.MieScale), Blend(From.CloudBaseKm, To.CloudBaseKm),
        Blend(From.CloudDepthKm, To.CloudDepthKm), Blend(From.Wetness, To.Wetness),
        Blend(From.Puddles, To.Puddles), Blend(From.WindSpeed, To.WindSpeed),
        Blend(From.Gust, To.Gust), Blend(From.Precipitation, To.Precipitation)
    };
}

void FCairnWeatherTransition::SetTarget(ECairnWeatherPreset Preset, float Seconds)
{
    if (!FMath::IsFinite(Seconds) || static_cast<uint8>(Preset) > static_cast<uint8>(ECairnWeatherPreset::Squall))
    {
        return;
    }
    TargetPreset = Preset;
    Start = Current;
    Target = FCairnWeatherState::ForPreset(Preset);
    Duration = FMath::Max(Seconds, 0.f);
    Elapsed = 0.0;
    if (Duration == 0.0)
    {
        Current = Target;
    }
}

bool FCairnWeatherTransition::Advance(float DeltaSeconds)
{
    if (Elapsed >= Duration || !FMath::IsFinite(DeltaSeconds) || DeltaSeconds <= 0.f)
    {
        return false;
    }
    Elapsed = FMath::Min(Duration, Elapsed + DeltaSeconds);
    const float T = static_cast<float>(Elapsed / Duration);
    const float Weight = T * T * (3.f - 2.f * T);
    Current = Elapsed >= Duration ? Target : FCairnWeatherState::Interpolate(Start, Target, Weight);
    return true;
}
