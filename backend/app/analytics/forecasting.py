import warnings
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.seasonal import seasonal_decompose


def run_time_series_analysis(
    df: pd.DataFrame,
    date_column: str,
    target_column: str,
    periods: int = 6,
    freq: str = "auto",
) -> Dict[str, Any]:
    """
    Perform time-series aggregation, rolling averages, period-over-period growth,
    decomposition, and Exponential Smoothing forecasting with prediction intervals.
    """
    if date_column not in df.columns or target_column not in df.columns:
        return {"available": False, "reason": "Specified date or target column not found in dataset."}

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        dt = pd.to_datetime(df[date_column], errors="coerce")
    val = pd.to_numeric(df[target_column], errors="coerce")

    ts_df = pd.DataFrame({"dt": dt, "val": val}).dropna().sort_values("dt")
    if len(ts_df) < 6:
        return {
            "available": False,
            "reason": f"Time-series analysis requires at least 6 valid date-value pairs (found {len(ts_df)}).",
        }

    span_days = int((ts_df["dt"].max() - ts_df["dt"].min()).days)
    if freq == "auto":
        if span_days >= 730:
            chosen_freq = "M"
        elif span_days >= 90:
            chosen_freq = "W" if len(ts_df) >= 24 else "M"
        else:
            chosen_freq = "D"
    else:
        chosen_freq = freq

    freq_map = {"D": "D", "W": "W", "M": "ME", "Q": "QE", "Y": "YE"}
    pd_freq = freq_map.get(chosen_freq, "ME")

    series = ts_df.set_index("dt")["val"].resample(pd_freq).sum()
    # Keep non-empty span and drop trailing/leading all-zero artifacts if sparse
    if len(series) < 6:
        # Fall back to raw sorted observations if resampling collapsed too much
        chosen_freq = "D"
        series = ts_df.groupby("dt")["val"].sum().sort_index()

    n_obs = len(series)
    rolling_win = min(3, max(2, n_obs // 4))
    rolling_avg = series.rolling(window=rolling_win, min_periods=1).mean()
    pct_change = series.pct_change().replace([np.inf, -np.inf], np.nan)

    historical = []
    for idx, v in series.items():
        r_v = rolling_avg.loc[idx]
        g_v = pct_change.loc[idx]
        historical.append(
            {
                "date": idx.strftime("%Y-%m-%d"),
                "value": round(float(v), 4),
                "rolling_avg": round(float(r_v), 4) if not pd.isna(r_v) else None,
                "growth_pct": round(float(g_v) * 100, 2) if not pd.isna(g_v) else None,
            }
        )

    # Trend slope via linear fit
    x_idx = np.arange(n_obs, dtype=float)
    slope = float(np.polyfit(x_idx, series.values, 1)[0]) if n_obs >= 3 else 0.0
    trend_direction = "upward" if slope > 0 else ("downward" if slope < 0 else "flat")

    # Seasonal decomposition if enough observations
    decomposition_info = None
    seasonal_period = 12 if chosen_freq == "M" else (4 if chosen_freq == "Q" else (7 if chosen_freq == "D" else 4))
    if n_obs >= seasonal_period * 2 and series.std() > 0:
        try:
            decomp = seasonal_decompose(series, model="additive", period=seasonal_period, extrapolate_trend="freq")
            decomposition_info = {
                "period": seasonal_period,
                "seasonal_strength": round(
                    float(max(0.0, 1.0 - np.var(decomp.resid.dropna()) / max(np.var((decomp.seasonal + decomp.resid).dropna()), 1e-9))),
                    3,
                ),
                "trend_values": [round(float(x), 4) if not pd.isna(x) else None for x in decomp.trend],
                "seasonal_values": [round(float(x), 4) if not pd.isna(x) else None for x in decomp.seasonal],
            }
        except Exception:
            decomposition_info = None

    # Forecasting eligibility check
    forecast_eligible = n_obs >= 8
    forecast_points: List[Dict[str, Any]] = []
    forecast_note = ""
    model_used = None

    if not forecast_eligible:
        forecast_note = (
            f"Forecasting skipped: at least 8 aggregated time periods are required for reliable projection (currently {n_obs})."
        )
    else:
        try:
            use_seasonal = n_obs >= seasonal_period * 2 and seasonal_period >= 2
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                if use_seasonal:
                    hw = ExponentialSmoothing(
                        series.values,
                        trend="add",
                        seasonal="add",
                        seasonal_periods=seasonal_period,
                    ).fit(optimized=True)
                    model_used = f"Holt-Winters Additive (seasonal period={seasonal_period})"
                else:
                    hw = ExponentialSmoothing(series.values, trend="add", seasonal=None).fit(optimized=True)
                    model_used = "Holt Linear Trend (Exponential Smoothing)"

            preds = hw.forecast(periods)
            resid_std = float(np.std(series.values - hw.fittedvalues)) if len(hw.fittedvalues) == n_obs else float(series.std())
            last_date = series.index[-1]
            future_dates = pd.date_range(start=last_date, periods=periods + 1, freq=pd_freq)[1:]

            for step_i, (f_dt, f_val) in enumerate(zip(future_dates, preds), start=1):
                # Prediction interval widens with sqrt(horizon)
                margin = 1.96 * resid_std * np.sqrt(step_i)
                forecast_points.append(
                    {
                        "date": f_dt.strftime("%Y-%m-%d"),
                        "forecast": round(float(f_val), 4),
                        "lower_95": round(float(f_val - margin), 4),
                        "upper_95": round(float(f_val + margin), 4),
                    }
                )
            forecast_note = (
                "Forecast assumes historical trend/seasonality patterns persist and shows 95% prediction intervals. "
                "External shocks or structural breaks are not captured."
            )
        except Exception as exc:
            forecast_eligible = False
            forecast_note = f"Forecasting could not converge cleanly on this series: {exc}"

    valid_growths = [p["growth_pct"] for p in historical if p["growth_pct"] is not None]
    avg_growth = round(float(np.mean(valid_growths)), 2) if valid_growths else None

    return {
        "available": True,
        "date_column": date_column,
        "target_column": target_column,
        "frequency": chosen_freq,
        "observations": n_obs,
        "span_days": span_days,
        "trend_direction": trend_direction,
        "trend_slope_per_period": round(slope, 4),
        "average_period_growth_pct": avg_growth,
        "historical": historical,
        "decomposition": decomposition_info,
        "forecast_eligible": forecast_eligible,
        "model_used": model_used,
        "forecast": forecast_points,
        "uncertainty_note": forecast_note,
    }
