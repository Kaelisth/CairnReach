#pragma once

#include "Materials/MaterialExpressionCustom.h"
#include "MaterialExpressionCairnHex.generated.h"

/** Three translated UVs plus a partition of unity; input is the continuous scaled UV. */
UCLASS(hidecategories=(MaterialExpressionCustom))
class CAIRNREACH_API UMaterialExpressionCairnHex : public UMaterialExpressionCustom
{
    GENERATED_BODY()

public:
    UMaterialExpressionCairnHex(const FObjectInitializer& ObjectInitializer);
    virtual void Serialize(FStructuredArchive::FRecord Record) override;

#if WITH_EDITOR
    virtual void PostLoad() override;
    virtual void PostDuplicate(bool bDuplicateForPIE) override;
    virtual bool Modify(bool bAlwaysMarkDirty = true) override;
    virtual int32 Compile(FMaterialCompiler* Compiler, int32 OutputIndex) override;
    virtual void GetCaption(TArray<FString>& OutCaptions) const override;
    virtual FText GetCreationName() const override;
    virtual void PostEditChangeProperty(FPropertyChangedEvent& Event) override;
    virtual TArrayView<FExpressionInput*> GetInputsView() override;
    virtual FExpressionInput* GetInput(int32 Index) override;
    virtual FName GetInputName(int32 Index) const override;
    virtual uint32 GetInputType(int32 Index) override;
    virtual uint32 GetOutputType(int32 Index) override;
    virtual bool IsResultMaterialAttributes(int32 Index) override;
    virtual void GetIncludeFilePaths(TSet<FString>& Paths) const override;
    virtual bool GenerateHLSLExpression(FMaterialHLSLGenerator& Generator, UE::HLSLTree::FScope& Scope,
        int32 OutputIndex, const UE::HLSLTree::FExpression*& OutExpression) const override;

#endif

private:
#if WITH_EDITOR
    void RebuildOutputs();
#endif

#if WITH_EDITORONLY_DATA
    // UE 5.5's MinimalAPI Custom does not export its compiler/vtable implementations.
    // Keep the native expression and its one real input owned by this graph node for
    // its whole lifetime. Both translators follow the same serialized connection.
    UPROPERTY(Instanced)
    TObjectPtr<UMaterialExpressionCustom> CompilerNode;
#endif
};
