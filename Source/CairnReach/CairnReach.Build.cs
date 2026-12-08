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
        PrivateDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "RenderCore" });
    }
}
