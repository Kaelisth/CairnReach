#include "CairnAtmosphereController.h"
#include "CairnWeatherModel.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/PackageName.h"
#include "UObject/UObjectGlobals.h"

namespace
{
const FName PrimaryTag(TEXT("Cairn.Atmosphere.Primary"));
const TCHAR* CollectionPackage = TEXT("/Game/Cairn/Materials/MPC_CairnWeather");
const TCHAR* CollectionObject = TEXT("/Game/Cairn/Materials/MPC_CairnWeather.MPC_CairnWeather");

template<typename ComponentType>
int32 FixturePriority(const ComponentType*) { return 1; }

int32 FixturePriority(const UDirectionalLightComponent* Light)
{
    // Index 1 is conventionally the moon. Preserve it even if it is the only light.
    if (Light->bAtmosphereSunLight && Light->AtmosphereSunLightIndex == 1)
    {
        return -1;
    }
    return Light->bAtmosphereSunLight ? 2 : 1;
}

template<typename ComponentType>
ComponentType* ResolveComponent(ACairnAtmosphereController& Controller, ComponentType* Previous)
{
    ComponentType* Best = nullptr;
    int32 BestPriority = -1;
    for (TActorIterator<AActor> Actor(Controller.GetWorld()); Actor; ++Actor)
    {
        if (Actor->IsA<ACairnAtmosphereController>() || Actor->IsActorBeingDestroyed())
        {
            continue;
        }
        TInlineComponentArray<ComponentType*> Components;
        Actor->GetComponents(Components);
        for (ComponentType* Candidate : Components)
        {
            if (!IsValid(Candidate) || !Candidate->IsRegistered() || !Candidate->IsVisible())
            {
                continue;
            }
            int32 Priority = FixturePriority(Candidate);
            if (Priority < 0)
            {
                continue;
            }
            Priority += Actor->ActorHasTag(PrimaryTag) ? 10 : 0;
            if (Priority > BestPriority || (Priority == BestPriority && Candidate->GetPathName() < Best->GetPathName()))
            {
                Best = Candidate;
                BestPriority = Priority;
            }
        }
    }
    if (Best)
    {
        if (Previous && Previous->GetOwner() == &Controller)
        {
            Controller.RemoveInstanceComponent(Previous);
            Previous->DestroyComponent();
        }
        if (Best->Mobility != EComponentMobility::Movable)
        {
            Best->SetMobility(EComponentMobility::Movable);
        }
        return Best;
    }
    if (Previous && Previous->GetOwner() == &Controller)
    {
        return Previous;
    }
    ComponentType* Component = NewObject<ComponentType>(&Controller, NAME_None, RF_Transient);
    Controller.AddInstanceComponent(Component);
    Component->SetupAttachment(Controller.GetRootComponent());
    Component->SetMobility(EComponentMobility::Movable);
    Component->RegisterComponent();
    return Component;
}
}

ACairnAtmosphereController::ACairnAtmosphereController()
{
    PrimaryActorTick.bCanEverTick = false;
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("AtmosphereRoot"));
}

bool ACairnAtmosphereController::IsSceneFixture(const AActor& Actor)
{
    if (Actor.IsA<ACairnAtmosphereController>())
    {
        return false;
    }
    for (const UActorComponent* Component : Actor.GetComponents())
    {
        if (IsValid(Component) && (Component->IsA<UDirectionalLightComponent>() ||
            Component->IsA<USkyLightComponent>() || Component->IsA<USkyAtmosphereComponent>() ||
            Component->IsA<UVolumetricCloudComponent>() || Component->IsA<UExponentialHeightFogComponent>()))
        {
            return true;
        }
    }
    return false;
}

bool ACairnAtmosphereController::HasValidScene() const
{
    return Sun.IsValid() && SkyLight.IsValid() && Sky.IsValid() && Clouds.IsValid() && Fog.IsValid();
}

void ACairnAtmosphereController::ResolveScene()
{
    UDirectionalLightComponent* SelectedSun = ResolveComponent(*this, Sun.Get());
    if (SelectedSun != Sun.Get() && SelectedSun->GetOwner() != this)
    {
        SolarAzimuth = SelectedSun->GetComponentRotation().Yaw;
    }
    Sun = SelectedSun;
    Sun->SetAtmosphereSunLight(true);
    Sun->SetAtmosphereSunLightIndex(0);
    Sun->SetUseTemperature(true);

    SkyLight = ResolveComponent(*this, SkyLight.Get());
    SkyLight->SetRealTimeCapture(true);
    Sky = ResolveComponent(*this, Sky.Get());
    Clouds = ResolveComponent(*this, Clouds.Get());
    if (!Clouds->Material)
    {
        // UE 5.5's UVolumetricCloudComponent constructor hard-references the engine's volume-domain MI.
        Clouds->SetMaterial(GetDefault<UVolumetricCloudComponent>()->Material.Get());
    }
    Fog = ResolveComponent(*this, Fog.Get());
    Fog->SetVolumetricFog(true);

    if (!bCollectionChecked)
    {
        bCollectionChecked = true;
        // Phase 2 also runs before the editor bootstrap has authored the collection.
        if (FPackageName::DoesPackageExist(CollectionPackage))
        {
            WeatherCollection = LoadObject<UMaterialParameterCollection>(nullptr, CollectionObject);
        }
        if (!WeatherCollection)
        {
            UE_LOG(LogTemp, Display, TEXT("Cairn: run bootstrap_cairn.py to connect MPC_CairnWeather to surface materials."));
        }
    }
}

void ACairnAtmosphereController::Apply(const FCairnWeatherState& State, float SolarElevation)
{
    if (Sun.IsValid())
    {
        const float Twilight = FMath::SmoothStep(-6.f, 0.f, SolarElevation);
        Sun->SetWorldRotation(FRotator(-SolarElevation, SolarAzimuth, 0.f));
        // Sky Atmosphere computes the wavelength-dependent attenuation along the solar path.
        Sun->SetIntensity(State.SunLux * Twilight);
        Sun->SetTemperature(State.SunKelvin);
    }
    if (Sky.IsValid())
    {
        Sky->SetMieScatteringScale(State.MieScale);
    }
    if (Clouds.IsValid())
    {
        Clouds->SetLayerBottomAltitude(State.CloudBaseKm);
        Clouds->SetLayerHeight(State.CloudDepthKm);
        Clouds->SetSkyLightCloudBottomOcclusion(FMath::Clamp(.12f + .27f * State.CloudDepthKm, 0.f, .92f));
    }
    if (Fog.IsValid())
    {
        Fog->SetFogDensity(State.FogDensity);
        Fog->SetFogHeightFalloff(State.FogHeightFalloff);
        Fog->SetVolumetricFogExtinctionScale(1.f + State.Precipitation);
    }
    if (WeatherCollection)
    {
        if (UMaterialParameterCollectionInstance* Instance = GetWorld()->GetParameterCollectionInstance(WeatherCollection))
        {
            static const FName Wetness(TEXT("Wetness")), Puddles(TEXT("Puddles")), WindSpeed(TEXT("WindSpeed")), Gust(TEXT("Gust"));
            Instance->SetScalarParameterValue(Wetness, State.Wetness);
            Instance->SetScalarParameterValue(Puddles, State.Puddles);
            Instance->SetScalarParameterValue(WindSpeed, State.WindSpeed);
            Instance->SetScalarParameterValue(Gust, State.Gust);
        }
    }
}
