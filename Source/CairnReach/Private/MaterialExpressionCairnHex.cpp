#include "Materials/MaterialExpressionCairnHex.h"
#include "Serialization/StructuredArchive.h"

#if WITH_EDITOR
#include "MaterialCompiler.h"
#endif

UMaterialExpressionCairnHex::UMaterialExpressionCairnHex(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer)
{
#if WITH_EDITORONLY_DATA
    CompilerNode = CreateEditorOnlyDefaultSubobject<UMaterialExpressionCustom>(TEXT("HexCompiler"));
    if (CompilerNode)
    {
        CompilerNode->SetFlags(RF_Transactional);
    }
    Description = TEXT("Cairn | Stochastic hex coordinates");
    Code = TEXT("return CairnHexUV(ScaledUV, UV1, UV2, Weights);");
    OutputType = CMOT_Float2;
    IncludeFilePaths = { TEXT("/CairnReach/CairnHex.ush") };
    Inputs.SetNum(1);
    Inputs[0].InputName = TEXT("ScaledUV");
    AdditionalOutputs.Reset();
    for (const FName Name : { FName(TEXT("UV1")), FName(TEXT("UV2")), FName(TEXT("Weights")) })
    {
        FCustomOutput& Pin = AdditionalOutputs.AddDefaulted_GetRef();
        Pin.OutputName = Name;
        Pin.OutputType = Name == TEXT("Weights") ? CMOT_Float3 : CMOT_Float2;
    }
#if WITH_EDITOR
    RebuildOutputs();
#endif
#endif
}

void UMaterialExpressionCairnHex::Serialize(FStructuredArchive::FRecord Record)
{
    // This node first exists in 5.5. No older stock Custom shader strings need migrating.
    UMaterialExpression::Serialize(Record);
}

#if WITH_EDITOR
void UMaterialExpressionCairnHex::RebuildOutputs()
{
#if IS_MONOLITHIC
    UMaterialExpressionCustom::RebuildOutputs();
#else
    // The 5.5 editor DLL does not export the base's non-virtual RebuildOutputs.
    Outputs.Reset(1 + AdditionalOutputs.Num());
    bShowOutputNameOnPin = true;
    Outputs.Emplace(TEXT("UV0"));
    for (const FCustomOutput& Pin : AdditionalOutputs)
    {
        Outputs.Emplace(Pin.OutputName);
    }
#endif
    Outputs[0].OutputName = TEXT("UV0");
    if (CompilerNode)
    {
        CompilerNode->Description = Description;
        CompilerNode->Code = Code;
        CompilerNode->OutputType = OutputType;
        CompilerNode->IncludeFilePaths = IncludeFilePaths;
        // Preserve the serialized connection on reload, copy/paste and undo.
        CompilerNode->Inputs.SetNum(1);
        CompilerNode->Inputs[0].InputName = TEXT("ScaledUV");
        CompilerNode->AdditionalOutputs = AdditionalOutputs;
        CompilerNode->Outputs = Outputs;
    }
}

void UMaterialExpressionCairnHex::PostLoad()
{
    UMaterialExpression::PostLoad();
    if (CompilerNode)
    {
        CompilerNode->ConditionalPostLoad();
    }
    RebuildOutputs();
}

void UMaterialExpressionCairnHex::PostDuplicate(bool bDuplicateForPIE)
{
    UMaterialExpression::PostDuplicate(bDuplicateForPIE);
    RebuildOutputs();
}

bool UMaterialExpressionCairnHex::Modify(bool bAlwaysMarkDirty)
{
    if (CompilerNode)
    {
        CompilerNode->Modify(bAlwaysMarkDirty);
    }
    return UMaterialExpression::Modify(bAlwaysMarkDirty);
}

int32 UMaterialExpressionCairnHex::Compile(FMaterialCompiler* Compiler, int32 OutputIndex)
{
    UMaterialExpression* Native = CompilerNode.Get();
    return Native ? Native->Compile(Compiler, OutputIndex) : Compiler->Error(TEXT("Cairn hex compiler subobject is missing"));
}

bool UMaterialExpressionCairnHex::GenerateHLSLExpression(FMaterialHLSLGenerator& Generator,
    UE::HLSLTree::FScope& Scope, int32 OutputIndex, const UE::HLSLTree::FExpression*& OutExpression) const
{
    const UMaterialExpression* Native = CompilerNode.Get();
    return Native && Native->GenerateHLSLExpression(Generator, Scope, OutputIndex, OutExpression);
}

void UMaterialExpressionCairnHex::GetCaption(TArray<FString>& OutCaptions) const
{
    OutCaptions.Add(Description);
}

FText UMaterialExpressionCairnHex::GetCreationName() const
{
    return NSLOCTEXT("CairnReach", "HexCoordinates", "Cairn Hex Coordinates");
}

void UMaterialExpressionCairnHex::PostEditChangeProperty(FPropertyChangedEvent& Event)
{
    RebuildOutputs();
    UMaterialExpression::PostEditChangeProperty(Event);
}

TArrayView<FExpressionInput*> UMaterialExpressionCairnHex::GetInputsView()
{
    CachedInputs.Reset(1);
    if (FExpressionInput* UV = GetInput(0))
    {
        CachedInputs.Add(UV);
    }
    return CachedInputs;
}

FExpressionInput* UMaterialExpressionCairnHex::GetInput(int32 Index)
{
    UMaterialExpression* Native = CompilerNode.Get();
    return Native ? Native->GetInput(Index) : nullptr;
}

FName UMaterialExpressionCairnHex::GetInputName(int32 Index) const
{
    return Index == 0 ? FName(TEXT("ScaledUV")) : NAME_None;
}

uint32 UMaterialExpressionCairnHex::GetInputType(int32 Index)
{
    return Index == 0 ? MCT_Float2 : MCT_Unknown;
}

uint32 UMaterialExpressionCairnHex::GetOutputType(int32 Index)
{
    return Index == 3 ? MCT_Float3 : (Index >= 0 && Index < 3 ? MCT_Float2 : MCT_Unknown);
}

bool UMaterialExpressionCairnHex::IsResultMaterialAttributes(int32 Index)
{
    return false;
}

void UMaterialExpressionCairnHex::GetIncludeFilePaths(TSet<FString>& Paths) const
{
    Paths.Append(IncludeFilePaths);
}
#endif
