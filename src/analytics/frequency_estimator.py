"""Estimate periodic movement from continuous landmark signals."""

import math
import numpy as np

from scipy.signal import find_peaks, periodogram


class FrequencyEstimator:
    """Extract frequency and cycle evidence from signed coordinates."""

    def __init__(
        self,
        fps,
        min_frequency=0.5,
        max_frequency=5.0,
        min_duration=3.0,
        min_cycles=3,
        min_amplitude=0.15,
        max_cycle_cv=0.25,
    ):

        if not math.isfinite(fps) or fps <= 0:
            raise ValueError("Invalid FPS.")

        if not 0 < min_frequency < max_frequency < fps / 2:
            raise ValueError("Invalid frequency range.")

        if min_duration <= 0 or min_cycles < 1:
            raise ValueError("Invalid duration or cycle requirement.")

        if min_amplitude <= 0 or max_cycle_cv < 0:
            raise ValueError("Invalid evidence thresholds.")

        self.fps = fps
        self.min_frequency = min_frequency
        self.max_frequency = max_frequency
        self.min_duration = min_duration
        self.min_cycles = min_cycles
        self.min_amplitude = min_amplitude
        self.max_cycle_cv = max_cycle_cv

    def estimate(self, timestamps, values):

        times = np.asarray(timestamps, dtype=float)
        signal = np.asarray(values, dtype=float)

        if (
            times.ndim != 1
            or signal.ndim != 1
            or len(times) != len(signal)
        ):
            raise ValueError("Invalid signal dimensions.")

        result = {
            "status": "insufficient_evidence",
            "sample_count": len(signal),
            "duration_seconds": 0.0,
            "dominant_frequency_hz": None,
            "cycle_frequency_hz": None,
            "frequency_resolution_hz": None,
            "amplitude": None,
            "cycle_count": 0,
            "recurrence_cv": None,
            "peak_indices": [],
            "trough_indices": [],
            "cycle_periods_seconds": [],
            "frequency_agreement": False,
            "periodicity_supported": False,
            "reason": None,
        }

        def reject(reason):

            result["reason"] = reason
            return result

        if len(signal) < 3:
            return reject("insufficient_samples")

        if not (
            np.all(np.isfinite(times))
            and np.all(np.isfinite(signal))
        ):
            return reject("non_finite_signal")

        intervals = np.diff(times)

        expected_dt = 1 / self.fps

        if not np.allclose(
            intervals,
            expected_dt,
            rtol=0.05,
            atol=1e-6,
        ):
            return reject("discontinuous_or_irregular_timestamps")

        duration = float(times[-1] - times[0])

        result["duration_seconds"] = duration

        if duration < self.min_duration:
            return reject("insufficient_duration")

        amplitude = float(np.ptp(signal))

        result["amplitude"] = amplitude

        if amplitude < self.min_amplitude:
            return reject("insufficient_amplitude")

        # Frequency-domain evidence.

        frequencies, power = periodogram(
            signal,
            fs=self.fps,
            window="hann",
            detrend="linear",
        )

        power[0] = 0

        if not np.any(power > 1e-12):
            return reject("no_spectral_evidence")

        dominant = float(
            frequencies[np.argmax(power)]
        )

        resolution = self.fps / len(signal)

        result["dominant_frequency_hz"] = dominant
        result["frequency_resolution_hz"] = resolution

        if not (
            self.min_frequency - resolution / 2
            <= dominant
            <= self.max_frequency + resolution / 2
        ):
            return reject("frequency_outside_supported_range")

        # Time-domain evidence.

        minimum_distance = max(
            1,
            int(self.fps / self.max_frequency),
        )

        peaks, _ = find_peaks(
            signal,
            prominence=self.min_amplitude / 2,
            distance=minimum_distance,
        )

        troughs, _ = find_peaks(
            -signal,
            prominence=self.min_amplitude / 2,
            distance=minimum_distance,
        )

        result["peak_indices"] = peaks.tolist()
        result["trough_indices"] = troughs.tolist()

        if len(peaks) < self.min_cycles + 1:
            return reject("insufficient_complete_cycles")

        periods = []
        amplitudes = []

        for first, second in zip(peaks, peaks[1:]):

            period = float(
                times[second] - times[first]
            )

            internal_troughs = troughs[
                (troughs > first)
                & (troughs < second)
            ]

            if len(internal_troughs) == 0:
                return reject("cycle_missing_trough")

            trough = internal_troughs[
                np.argmin(signal[internal_troughs])
            ]

            cycle_amplitude = float(
                min(signal[first], signal[second])
                - signal[trough]
            )

            if cycle_amplitude < self.min_amplitude:
                return reject("insufficient_cycle_amplitude")

            periods.append(period)
            amplitudes.append(cycle_amplitude)

        result["cycle_count"] = len(periods)
        result["cycle_periods_seconds"] = periods

        mean_period = float(np.mean(periods))

        frequency = 1 / mean_period

        recurrence_cv = float(
            np.std(periods) / mean_period
        )

        result["cycle_frequency_hz"] = frequency
        result["recurrence_cv"] = recurrence_cv
        result["mean_cycle_amplitude"] = float(
            np.mean(amplitudes)
        )

        if not (
            self.min_frequency
            <= frequency
            <= self.max_frequency
        ):
            return reject("cycle_frequency_outside_range")

        if recurrence_cv > self.max_cycle_cv:
            return reject("irregular_cycle_periods")

        agreement = (
            abs(dominant - frequency) <= resolution
        )

        result["frequency_agreement"] = agreement

        if not agreement:
            return reject("spectral_and_cycle_disagreement")

        result["periodicity_supported"] = True
        result["status"] = "periodic_signal_evidence"
        result["reason"] = None

        result["start_seconds"] = float(
            times[peaks[0]]
        )

        result["end_seconds"] = float(
            times[peaks[-1]]
        )

        return result
