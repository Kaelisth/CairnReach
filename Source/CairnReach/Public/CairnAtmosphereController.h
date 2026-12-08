#pragma once

#include "GameFramework/Actor.h"
#include "CairnAtmosphereController.generated.h"

struct FCairnWeatherState;
class UDirectionalLightComponent;
class USkyLightComponent;
class USkyAtmosphereComponent;
class UVolumetricCloudComponent;
class UExponentialHeightFogComponent;
class UMaterialParameterCollection;

UCLASS()
class CAIRNREACH_API ACairnAtmosphereController : public AActor
{
    GENERATED_BODY()
public:
    ACairnAtmosphereController();
    static bool IsSceneFixture(const AActor& Actor);
    bool HasValidScene() const;
    void ResolveScene();
    void Apply(const FCairnWeatherState& State, float SolarElevation);
private:
    TWeakObjectPtr<UDirectionalLightComponent> Sun;
    TWeakObjectPtr<USkyLightComponent> SkyLight;
    TWeakObjectPtr<USkyAtmosphereComponent> Sky;
    TWeakObjectPtr<UVolumetricCloudComponent> Clouds;
    TWeakObjectPtr<UExponentialHeightFogComponent> Fog;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialParameterCollection> WeatherCollection;
    bool bCollectionChecked = false;
    float SolarAzimuth = 140.f;
};
