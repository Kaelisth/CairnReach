using UnrealBuildTool;

public class CairnReachEditorTarget : TargetRules
{
    public CairnReachEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V5;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_5;
        ExtraModuleNames.Add("CairnReach");
    }
}
