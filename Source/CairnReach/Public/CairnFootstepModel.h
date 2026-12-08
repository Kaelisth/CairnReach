#pragma once

#include "CairnMovementModel.h"

namespace Cairn::Footsteps
{
    class FDistanceCadence
    {
    public:
        // Distance is the observed ground travel since the previous sample, in centimetres.
        bool Advance(double DistanceCm, bool bGrounded, double DeltaSeconds)
        {
            constexpr double MaxFrameSeconds = 0.25;
            constexpr double ContactToleranceCm = 6.0;
            const double ContinuousTravel = 2.0 * Movement::LevelSpeedCmPerSecond * DeltaSeconds + ContactToleranceCm;
            if (!bGrounded || !std::isfinite(DistanceCm) || !std::isfinite(DeltaSeconds) ||
                DeltaSeconds <= 0.0 || DeltaSeconds > MaxFrameSeconds || DistanceCm < 0.0 || DistanceCm > ContinuousTravel)
            {
                TravelSinceStepCm = 0.0;
                return false;
            }

            TravelSinceStepCm += DistanceCm;
            if (TravelSinceStepCm < Movement::StepLengthCm)
            {
                return false;
            }

            // Discard whole crossed strides so a long step never queues sounds for future frames.
            TravelSinceStepCm = std::fmod(TravelSinceStepCm, Movement::StepLengthCm);
            return true;
        }

    private:
        double TravelSinceStepCm = 0.0;
    };

    inline int SelectVariation(int Count, int Previous, unsigned int Random)
    {
        if (Count <= 1)
        {
            return Count == 1 ? 0 : -1;
        }

        if (Previous < 0 || Previous >= Count)
        {
            return static_cast<int>(Random % static_cast<unsigned int>(Count));
        }

        // Pick from Count - 1 slots, then skip the previous recording's index.
        const int Slot = static_cast<int>(Random % static_cast<unsigned int>(Count - 1));
        return Slot >= Previous ? Slot + 1 : Slot;
    }
}
