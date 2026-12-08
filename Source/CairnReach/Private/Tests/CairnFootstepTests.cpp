#include "CairnFootstepModel.h"

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCairnFootstepDistanceTest, "CairnReach.Footsteps.Distance",
    EAutomationTestFlags::ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FCairnFootstepDistanceTest::RunTest(const FString& Parameters)
{
    using namespace Cairn::Footsteps;
    FDistanceCadence Cadence;
    TestFalse(TEXT("The initial partial stride stays silent"), Cadence.Advance(32.0, true, 0.2));
    TestTrue(TEXT("Exactly 72 cm triggers a step"), Cadence.Advance(40.0, true, 0.2));
    TestFalse(TEXT("Standing still produces no step"), Cadence.Advance(0.0, true, 0.2));

    Cadence.Advance(36.0, true, 0.2);
    TestFalse(TEXT("A teleport produces no step"), Cadence.Advance(500.0, true, 0.016));
    TestFalse(TEXT("A teleport discards earlier stride progress"), Cadence.Advance(36.0, true, 0.2));
    TestFalse(TEXT("A long frame cannot emit overdue steps"), Cadence.Advance(54.0, true, 0.8));
    TestFalse(TEXT("After a hitch there is no queued step"), Cadence.Advance(36.0, true, 0.2));
    TestFalse(TEXT("Air travel produces no step"), Cadence.Advance(36.0, false, 0.2));
    TestFalse(TEXT("Landing begins a fresh stride"), Cadence.Advance(36.0, true, 0.2));
    TestTrue(TEXT("Walking after landing resumes the cadence"), Cadence.Advance(40.0, true, 0.2));
    TestFalse(TEXT("An overshoot is carried into the next stride"), Cadence.Advance(32.0, true, 0.2));
    TestTrue(TEXT("Fractional stride progress survives successive frames"), Cadence.Advance(36.0, true, 0.2));

    for (const int32 Fps : { 30, 60, 120 })
    {
        FDistanceCadence Walk;
        int32 Steps = 0;
        for (int32 Frame = 0; Frame < Fps * 10; ++Frame)
        {
            Steps += Walk.Advance(Cairn::Movement::LevelSpeedCmPerSecond / Fps, true, 1.0 / Fps) ? 1 : 0;
        }
        TestEqual(TEXT("Ten seconds at nominal walking speed yields 21 steps"), Steps, 21);
    }
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCairnFootstepVariationTest, "CairnReach.Footsteps.Variation",
    EAutomationTestFlags::ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FCairnFootstepVariationTest::RunTest(const FString& Parameters)
{
    using Cairn::Footsteps::SelectVariation;
    TestEqual(TEXT("An empty bank returns no index"), SelectVariation(0, -1, 0), -1);
    TestEqual(TEXT("A single sample is always valid"), SelectVariation(1, 0, 123), 0);
    TestEqual(TEXT("First selection can use any slot"), SelectVariation(3, -1, 2), 2);
    TestEqual(TEXT("Shrinking a bank recovers from a stale index"), SelectVariation(2, 6, 4), 0);
    for (int Previous = 0; Previous < 4; ++Previous)
    {
        bool Seen[4]{};
        for (unsigned int Random = 0; Random < 3; ++Random)
        {
            const int Selected = SelectVariation(4, Previous, Random);
            const bool bValid = Selected >= 0 && Selected < 4 && Selected != Previous;
            TestTrue(TEXT("Every sample differs from the last"), bValid);
            if (bValid)
            {
                Seen[Selected] = true;
            }
        }
        for (int Index = 0; Index < 4; ++Index)
        {
            TestEqual(TEXT("All eligible recordings remain reachable"), Seen[Index], Index != Previous);
        }
    }
    return true;
}
#endif
