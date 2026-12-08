#pragma once

#include <algorithm>
#include <cmath>

namespace Cairn::Movement
{
    inline constexpr double LevelSpeedCmPerSecond = 155.0;
    inline constexpr double StepLengthCm = 72.0;
    inline constexpr double TwoPi = 6.2831853071795864769;

    // World Z is up. Solve N dot (dx, dy, dz) = 0 in the horizontal direction of travel.
    inline double SignedGrade(double NormalX, double NormalY, double NormalZ, double DirectionX, double DirectionY)
    {
        const double DirectionLength = std::hypot(DirectionX, DirectionY);
        if (NormalZ <= 0.01 || DirectionLength < 0.0001)
        {
            return 0.0;
        }
        const double RisePerMetre = -(NormalX * DirectionX + NormalY * DirectionY) / (NormalZ * DirectionLength);
        return std::clamp(RisePerMetre, -1.0, 1.0);
    }

    inline double GroundSpeedLimit(double Grade)
    {
        // Uphill effort is greater than the braking needed to descend the same slope.
        const double Effort = Grade >= 0.0 ? 0.58 : 0.32;
        return LevelSpeedCmPerSecond * (1.0 - Effort * std::min(std::abs(Grade), 1.0));
    }

    inline double Relax(double Current, double Target, double RatePerSecond, double DeltaSeconds)
    {
        const double Decay = std::exp(-std::max(0.0, RatePerSecond) * std::max(0.0, DeltaSeconds));
        return Target + (Current - Target) * Decay;
    }

    // A full left-right cycle covers two steps. Constant ground distance produces the same phase at any tick rate.
    inline double AdvanceGait(double Phase, double DistanceCm)
    {
        return std::fmod(Phase + TwoPi * std::max(0.0, DistanceCm) / (2.0 * StepLengthCm), TwoPi);
    }
}
