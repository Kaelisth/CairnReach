#pragma once

#include "CoreMinimal.h"
#include "CairnWeatherModel.generated.h"

UENUM(BlueprintType)
enum class ECairnWeatherPreset : uint8
{
    Clear, HighCloud, ValleyFog, Overcast, Rain, Squall
};

/** Direct normal illuminance (lux), correlated colour temperature (K), cloud layer dimensions (km).
 * WindSpeed is m/s. Wetness, Puddles, Gust and Precipitation are dimensionless.
 */
struct CAIRNREACH_API FCairnWeatherState
{
    float SunLux;
    float SunKelvin;
    float FogDensity;
    float FogHeightFalloff;
    float MieScale;
    float CloudBaseKm;
    float CloudDepthKm;
    float Wetness;
    float Puddles;
    float WindSpeed;
    float Gust;
    float Precipitation;

    static FCairnWeatherState ForPreset(ECairnWeatherPreset Preset);
    static FCairnWeatherState Interpolate(const FCairnWeatherState& From, const FCairnWeatherState& To, float Alpha);
};

class CAIRNREACH_API FCairnWeatherTransition
{
public:
    void SetTarget(ECairnWeatherPreset Preset, float Seconds);
    bool Advance(float DeltaSeconds);
    const FCairnWeatherState& GetCurrent() const { return Current; }
    ECairnWeatherPreset GetTargetPreset() const { return TargetPreset; }

private:
    FCairnWeatherState Current = FCairnWeatherState::ForPreset(ECairnWeatherPreset::Clear);
    FCairnWeatherState Start = Current;
    FCairnWeatherState Target = Current;
    ECairnWeatherPreset TargetPreset = ECairnWeatherPreset::Clear;
    double Elapsed = 0.0;
    double Duration = 0.0;
};
