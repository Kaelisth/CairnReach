#include "CairnWeatherSubsystem.h"
#include "CairnAtmosphereController.h"
#include "Engine/Level.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Containers/UnrealString.h"
#include "UObject/Class.h"

namespace
{
DEFINE_LOG_CATEGORY_STATIC(LogCairnWeather, Log, All);

UCairnWeatherSubsystem* FindWeather(UWorld* World)
{
    return World ? World->GetSubsystem<UCairnWeatherSubsystem>() : nullptr;
}

void WeatherCommand(const TArray<FString>& Args, UWorld* World)
{
    UCairnWeatherSubsystem* Weather = FindWeather(World);
    const TCHAR* Names[] = {TEXT("Clear"), TEXT("HighCloud"), TEXT("ValleyFog"), TEXT("Overcast"), TEXT("Rain"), TEXT("Squall")};
    float Seconds = 8.f;
    if (Weather && !Args.IsEmpty() && Args.Num() <= 2 &&
        (Args.Num() == 1 || (LexTryParseString(Seconds, *Args[1]) && FMath::IsFinite(Seconds) && Seconds >= 0.f)))
    {
        for (int32 Index = 0; Index < UE_ARRAY_COUNT(Names); ++Index)
        {
            if (Args[0].Equals(Names[Index], ESearchCase::IgnoreCase))
            {
                Weather->SetWeather(static_cast<ECairnWeatherPreset>(Index), Seconds);
                UE_LOG(LogCairnWeather, Display, TEXT("Weather: %s, blend %.2f s"), Names[Index], Seconds);
                return;
            }
        }
    }
    UE_LOG(LogCairnWeather, Display, TEXT("cairn.Weather Clear|HighCloud|ValleyFog|Overcast|Rain|Squall [seconds] (in a game world)"));
}

void SunCommand(const TArray<FString>& Args, UWorld* World)
{
    float Degrees = 0.f;
    UCairnWeatherSubsystem* Weather = FindWeather(World);
    if (Weather && Args.Num() == 1 && LexTryParseString(Degrees, *Args[0]) && FMath::IsFinite(Degrees))
    {
        Weather->SetSolarElevation(Degrees);
        UE_LOG(LogCairnWeather, Display, TEXT("Solar elevation %.1f deg"), Weather->GetSolarElevation());
        return;
    }
    UE_LOG(LogCairnWeather, Display, TEXT("cairn.SunElevation <degrees> (-6 to 90, in a game world)"));
}

void WeatherStatusCommand(const TArray<FString>& Args, UWorld* World)
{
    if (const UCairnWeatherSubsystem* Weather = FindWeather(World))
    {
        const FCairnWeatherState& S = Weather->GetWeatherState();
        const FString Target = StaticEnum<ECairnWeatherPreset>()->GetNameStringByValue(static_cast<int64>(Weather->GetTargetPreset()));
        UE_LOG(LogCairnWeather, Display,
            TEXT("Target %s | sun ref %.0f lx / %.0f K / elevation %.1f deg | fog %.3f | cloud base %.2f km, depth %.2f km | wet %.2f, puddles %.2f, wind %.1f m/s, gust %.2f, rain %.2f"),
            *Target, S.SunLux, S.SunKelvin, Weather->GetSolarElevation(), S.FogDensity,
            S.CloudBaseKm, S.CloudDepthKm, S.Wetness, S.Puddles, S.WindSpeed, S.Gust, S.Precipitation);
    }
}

FAutoConsoleCommandWithWorldAndArgs StatusCommand(TEXT("cairn.Weather.Status"),
    TEXT("Print target preset, current atmosphere and surface drivers."), FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(WeatherStatusCommand));
FAutoConsoleCommandWithWorldAndArgs SetWeatherCommand(TEXT("cairn.Weather"),
    TEXT("Set weather preset and optional blend seconds."), FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(WeatherCommand));
FAutoConsoleCommandWithWorldAndArgs SetSunCommand(TEXT("cairn.SunElevation"),
    TEXT("Set solar elevation in degrees (-6 to 90)."), FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(SunCommand));
}

bool UCairnWeatherSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
    return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

void UCairnWeatherSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
    Super::OnWorldBeginPlay(InWorld);
    bPlaying = InWorld.GetNetMode() != NM_DedicatedServer;
    if (bPlaying)
    {
        ActorSpawnedHandle = InWorld.AddOnActorSpawnedHandler(
            FOnActorSpawned::FDelegate::CreateUObject(this, &UCairnWeatherSubsystem::OnActorSpawned));
        LevelAddedHandle = FWorldDelegates::LevelAddedToWorld.AddUObject(this, &UCairnWeatherSubsystem::OnStreamingLevelChanged);
        LevelRemovedHandle = FWorldDelegates::LevelRemovedFromWorld.AddUObject(this, &UCairnWeatherSubsystem::OnStreamingLevelChanged);
        BindAtmosphere(InWorld);
        // A blueprint may create its sky components later in BeginPlay.
        bRebind = true;
    }
}

void UCairnWeatherSubsystem::OnActorSpawned(AActor* Actor)
{
    bRebind = bRebind || (IsValid(Actor) && ACairnAtmosphereController::IsSceneFixture(*Actor));
}

void UCairnWeatherSubsystem::OnStreamingLevelChanged(ULevel* Level, UWorld* World)
{
    if (World != GetWorld() || !Level || bRebind)
    {
        return;
    }
    // Most partition cells only contain landscape and dressing. Avoid rebuilding the
    // global atmosphere for those cells while walking the eight-kilometre route.
    for (AActor* Actor : Level->Actors)
    {
        if (IsValid(Actor) && ACairnAtmosphereController::IsSceneFixture(*Actor))
        {
            bRebind = true;
            return;
        }
    }
}

void UCairnWeatherSubsystem::BindAtmosphere(UWorld& World)
{
    if (!Atmosphere.IsValid())
    {
        for (TActorIterator<ACairnAtmosphereController> It(&World); It; ++It)
        {
            if (!It->IsActorBeingDestroyed())
            {
                Atmosphere = *It;
                break;
            }
        }
        if (!Atmosphere.IsValid())
        {
            FActorSpawnParameters Params;
            Params.OverrideLevel = World.PersistentLevel;
            Params.ObjectFlags |= RF_Transient;
            Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            Atmosphere = World.SpawnActor<ACairnAtmosphereController>(FVector::ZeroVector, FRotator::ZeroRotator, Params);
        }
    }
    if (Atmosphere.IsValid())
    {
        Atmosphere->ResolveScene();
        Atmosphere->Apply(Model.GetCurrent(), SolarElevation);
        bDirty = false;
    }
    bRebind = false;
}

void UCairnWeatherSubsystem::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    if (!bPlaying)
    {
        return;
    }
    const bool bChanged = Model.Advance(DeltaTime);
    if (bRebind || !Atmosphere.IsValid() || !Atmosphere->HasValidScene())
    {
        BindAtmosphere(GetWorldRef());
    }
    else if (bChanged || bDirty)
    {
        Atmosphere->Apply(Model.GetCurrent(), SolarElevation);
        bDirty = false;
    }
}

TStatId UCairnWeatherSubsystem::GetStatId() const
{
    RETURN_QUICK_DECLARE_CYCLE_STAT(UCairnWeatherSubsystem, STATGROUP_Tickables);
}

void UCairnWeatherSubsystem::SetWeather(ECairnWeatherPreset Preset, float TransitionSeconds)
{
    Model.SetTarget(Preset, TransitionSeconds);
    bDirty = true;
}

void UCairnWeatherSubsystem::SetSolarElevation(float Degrees)
{
    if (FMath::IsFinite(Degrees))
    {
        SolarElevation = FMath::Clamp(Degrees, -6.f, 90.f);
        bDirty = true;
    }
}

void UCairnWeatherSubsystem::Deinitialize()
{
    if (ActorSpawnedHandle.IsValid())
    {
        GetWorldRef().RemoveOnActorSpawnedHandler(ActorSpawnedHandle);
    }
    FWorldDelegates::LevelAddedToWorld.Remove(LevelAddedHandle);
    FWorldDelegates::LevelRemovedFromWorld.Remove(LevelRemovedHandle);
    bPlaying = false;
    Atmosphere.Reset();
    Super::Deinitialize();
}
