using UnrealBuildTool;

public class CairnReach : ModuleRules
{
    public CairnReach(ReadOnlyTargetRules Target) : base(Target)
    {
        if (Target.Version.MajorVersion != 5 || Target.Version.MinorVersion != 5)
        {
            throw new BuildException("Cairn Reach requires Unreal Engine 5.5.x.");
        }

        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "PhysicsCore" });
        PrivateDependencyModuleNames.AddRange(new[]
        {
            "CinematicCamera", "EnhancedInput", "InputCore", "RenderCore", "Slate", "SlateCore"
        });

        if (Target.bBuildEditor)
        {
            PrivateDependencyModuleNames.AddRange(new[] { "UnrealEd", "MaterialEditor" });
        }
    }
}
