#include "Materials/CairnMaterialExpressionLibrary.h"

#if WITH_EDITOR
#include "Materials/Material.h"
#include "Materials/MaterialExpression.h"
#endif

TArray<UMaterialExpression*> UCairnMaterialExpressionLibrary::SnapshotExpressions(UMaterial* Material)
{
    TArray<UMaterialExpression*> Result;
#if WITH_EDITOR
    if (Material)
    {
        for (UMaterialExpression* Expression : Material->GetExpressions())
        {
            Result.Add(Expression);
        }
    }
#endif
    return Result;
}

bool UCairnMaterialExpressionLibrary::ConnectWorldPositionOffset(UMaterialExpression* Source)
{
#if WITH_EDITOR
    UMaterial* Material = Source ? Cast<UMaterial>(Source->GetOuter()) : nullptr;
    if (Material)
    {
        if (FExpressionInput* Target = Material->GetExpressionInputForProperty(MP_WorldPositionOffset))
        {
            Target->Connect(0, Source);
            return true;
        }
    }
#endif
    return false;
}
