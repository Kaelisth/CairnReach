#include "HAL/PlatformProperties.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "ShaderCore.h"

class FCairnReachModule final : public FDefaultGameModuleImpl
{
public:
    virtual void StartupModule() override
    {
        // The editor and cook resolve source includes. Packaged targets read cooked shader libraries.
        if (!FPlatformProperties::RequiresCookedData())
        {
            const FString VirtualDirectory = TEXT("/CairnReach");
            if (!AllShaderSourceDirectoryMappings().Contains(VirtualDirectory))
            {
                const FString ShaderDirectory = FPaths::ConvertRelativePathToFull(
                    FPaths::Combine(FPaths::ProjectDir(), TEXT("Shaders")));
                AddShaderSourceDirectoryMapping(VirtualDirectory, ShaderDirectory);
            }
        }
    }
};

IMPLEMENT_PRIMARY_GAME_MODULE(FCairnReachModule, CairnReach, "CairnReach");
