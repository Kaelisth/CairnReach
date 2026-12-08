#pragma once

#include "CoreMinimal.h"

class APlayerController;
class SWidget;

/** Make a local viewport panel. Its close action returns input to the local player. */
CAIRNREACH_API TSharedRef<SWidget> MakeCairnPhotoPanel(APlayerController* Owner, TFunction<void()> Close);

/** End the camera edit session before detaching the widget returned by MakeCairnPhotoPanel. */
CAIRNREACH_API void RestoreCairnPhotoPanel(const TSharedRef<SWidget>& Panel);
