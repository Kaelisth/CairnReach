#pragma once

#include "Kismet/BlueprintFunctionLibrary.h"
#include "CairnMaterialExpressionLibrary.generated.h"

class UMaterial;
class UMaterialExpression;

UCLASS()
class CAIRNREACH_API UCairnMaterialExpressionLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintCallable, Category="Cairn|Material authoring")
    static TArray<UMaterialExpression*> SnapshotExpressions(UMaterial* Material);

    // UE 5.5 hides MP_WorldPositionOffset in the reflected Python enum.
    UFUNCTION(BlueprintCallable, Category="Cairn|Material authoring")
    static bool ConnectWorldPositionOffset(UMaterialExpression* Source);
};
