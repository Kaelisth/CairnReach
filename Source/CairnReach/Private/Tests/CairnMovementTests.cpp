#include "CairnMovementModel.h"

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCairnGroundGradeTest, "CairnReach.Movement.GroundGrade",
    EAutomationTestFlags::ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FCairnGroundGradeTest::RunTest(const FString& Parameters)
{
    using namespace Cairn::Movement;
    const double Uphill = SignedGrade(-0.5, 0.0, 1.0, 3.0, 0.0);
    const double Downhill = SignedGrade(-0.5, 0.0, 1.0, -9.0, 0.0);
    TestEqual(TEXT("Uphill rise per metre"), Uphill, 0.5);
    TestEqual(TEXT("Turning back reverses signed grade"), Downhill, -0.5);
    TestEqual(TEXT("Cross-slope travel stays level"), SignedGrade(-0.5, 0.0, 1.0, 0.0, 3.0), 0.0);
    TestEqual(TEXT("Idle has neutral grade"), SignedGrade(-0.5, 0.0, 1.0, 0.0, 0.0), 0.0);
    TestEqual(TEXT("A wall cannot provide a walkable grade"), SignedGrade(-1.0, 0.0, 0.0, 1.0, 0.0), 0.0);
    TestEqual(TEXT("Level ground retains nominal speed"), GroundSpeedLimit(0.0), LevelSpeedCmPerSecond);
    TestTrue(TEXT("Ascent costs more than descent"), GroundSpeedLimit(Uphill) < GroundSpeedLimit(Downhill));
    TestTrue(TEXT("Both directions slow down"), GroundSpeedLimit(Downhill) < GroundSpeedLimit(0.0));
    TestTrue(TEXT("An extreme grade retains positive speed"), GroundSpeedLimit(10.0) > 0.0);
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCairnGaitResponseTest, "CairnReach.Movement.GaitAndFrameRate",
    EAutomationTestFlags::ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FCairnGaitResponseTest::RunTest(const FString& Parameters)
{
    using namespace Cairn::Movement;
    for (const int32 Frames : { 30, 60, 120 })
    {
        double Weight = 0.0;
        double Phase = 0.0;
        for (int32 Frame = 0; Frame < Frames; ++Frame)
        {
            Weight = Relax(Weight, 1.0, 7.0, 1.0 / Frames);
            Phase = AdvanceGait(Phase, LevelSpeedCmPerSecond / Frames);
        }
        TestTrue(TEXT("One second gives equal response across frame rates"), std::abs(Weight - Relax(0, 1, 7, 1)) < 1.e-9);
        TestTrue(TEXT("Equal travel gives equal gait phase"), std::abs(Phase - AdvanceGait(0, LevelSpeedCmPerSecond)) < 1.e-9);
    }
    TestEqual(TEXT("A paused frame preserves the current response"), Relax(0.65, 0.0, 7.0, 0.0), 0.65);
    TestEqual(TEXT("A stationary character keeps phase"), AdvanceGait(0.4, 0.0), 0.4);
    TestTrue(TEXT("Two steps return to the same phase"), std::abs(AdvanceGait(0.25, 2.0 * StepLengthCm) - 0.25) < 1.e-9);
    TestTrue(TEXT("The gait settles after releasing movement"), Relax(1.0, 0.0, 7.0, 1.0) < 0.001);
    return true;
}
#endif
