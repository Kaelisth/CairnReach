#pragma once

#include "CairnWeatherModel.h"
#include "Subsystems/WorldSubsystem.h"
#include "CairnWeatherSubsystem.generated.h"

class ACairnAtmosphereController;
class AActor;
class ULevel;

UCLASS()
class CAIRNREACH_API UCairnWeatherSubsystem : public UTickableWorldSubsystem
{
    GENERATED_BODY()

public:
    virtual void OnWorldBeginPlay(UWorld& InWorld) override;
    virtual void Deinitialize() override;
    virtual void Tick(float DeltaTime) override;
    virtual TStatId GetStatId() const override;

    UFUNCTION(BlueprintCallable, Category="Cairn|Weather")
    void SetWeather(ECairnWeatherPreset Preset, float TransitionSeconds = 8.f);

    UFUNCTION(BlueprintCallable, Category="Cairn|Weather")
    void SetSolarElevation(float Degrees);

    UFUNCTION(BlueprintPure, Category="Cairn|Weather")
    float GetSolarElevation() const { return SolarElevation; }

    UFUNCTION(BlueprintPure, Category="Cairn|Weather")
    ECairnWeatherPreset GetTargetPreset() const { return Model.GetTargetPreset(); }

    const FCairnWeatherState& GetWeatherState() const { return Model.GetCurrent(); }

protected:
    virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

private:
    void BindAtmosphere(UWorld& World);
    void OnActorSpawned(AActor* Actor);
    void OnStreamingLevelChanged(ULevel* Level, UWorld* World);

    FCairnWeatherTransition Model;
    TWeakObjectPtr<ACairnAtmosphereController> Atmosphere;
    FDelegateHandle ActorSpawnedHandle;
    FDelegateHandle LevelAddedHandle;
    FDelegateHandle LevelRemovedHandle;
    float SolarElevation = 37.f;
    bool bRebind = false;
    bool bDirty = true;
    bool bPlaying = false;
};
