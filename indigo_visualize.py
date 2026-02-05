import os
import pandas as pd
from matplotlib import pyplot as plt
from matplotlib import animation
from matplotlib.widgets import Button
from matplotlib import gridspec

import indigo_alg as alg
from squeeze_rsi_strat import Strategy

def _to_timestamp(value):
    if value is None or value == "":
        return None
    return pd.Timestamp(value)


def _combine_trades(position_list, positions_outcomes, df):
    ts_series = pd.to_datetime(df["timestamp"])
    trades = []
    for idx, pos_item in enumerate(position_list):
        position, open_idx, open_ts = pos_item
        entry, size, sl, tp, buy_sell = position
        close_ts = None
        pnl = None
        close_price = None
        if idx < len(positions_outcomes):
            close_ts = positions_outcomes[idx][0]
            pnl = positions_outcomes[idx][1]
            if len(positions_outcomes[idx]) > 2:
                close_price = positions_outcomes[idx][2]
        close_idx = None
        if close_ts is not None:
            close_ts = _to_timestamp(close_ts)
            close_idx = int(ts_series.searchsorted(close_ts, side="right")) - 1
            if close_idx < 0:
                close_idx = 0
            if close_idx >= len(ts_series):
                close_idx = len(ts_series) - 1
        if pnl is None:
            result = "OPEN"
            exit_price = None
        elif pnl > 0:
            result = "TP"
            exit_price = close_price if close_price is not None else tp
        elif pnl < 0:
            result = "SL"
            exit_price = close_price if close_price is not None else sl
        else:
            result = "EVEN"
            exit_price = close_price if close_price is not None else entry
        trades.append(
            {
                "open_idx": int(open_idx),
                "open_ts": _to_timestamp(open_ts),
                "entry": float(entry),
                "sl": float(sl),
                "tp": float(tp),
                "side": int(buy_sell),
                "close_idx": max(int(open_idx), close_idx) if close_idx is not None else None,
                "close_ts": close_ts,
                "exit_price": exit_price,
                "result": result,
            }
        )
    return trades


def _draw_candles(ax, x, o, h, l, c):
    width = 0.6
    for i in range(len(o)):
        xi = x[i]
        color = "seagreen" if c[i] >= o[i] else "firebrick"
        ax.vlines(xi, l[i], h[i], color=color, linewidth=1)
        body_low = min(o[i], c[i])
        body_high = max(o[i], c[i])
        height = max(body_high - body_low, 0.01)
        rect = plt.Rectangle((xi - width / 2, body_low), width, height, color=color, alpha=0.7)
        ax.add_patch(rect)


def _setup_indicator_axes(fig, has_rsi, has_volume):
    if not has_rsi and not has_volume:
        ax_price = fig.add_subplot(111)
        return ax_price, None, None
    if has_rsi and has_volume:
        gs = gridspec.GridSpec(3, 1, height_ratios=[4, 1, 1], hspace=0.05)
        ax_price = fig.add_subplot(gs[0, 0])
        ax_rsi = fig.add_subplot(gs[1, 0], sharex=ax_price)
        ax_vol = fig.add_subplot(gs[2, 0], sharex=ax_price)
    elif has_rsi:
        gs = gridspec.GridSpec(2, 1, height_ratios=[4, 1], hspace=0.05)
        ax_price = fig.add_subplot(gs[0, 0])
        ax_rsi = fig.add_subplot(gs[1, 0], sharex=ax_price)
        ax_vol = None
    else:
        gs = gridspec.GridSpec(2, 1, height_ratios=[4, 1], hspace=0.05)
        ax_price = fig.add_subplot(gs[0, 0])
        ax_rsi = None
        ax_vol = fig.add_subplot(gs[1, 0], sharex=ax_price)
    if ax_rsi is not None:
        ax_rsi.set_ylim(0, 100)
        ax_rsi.set_yticks([0, 30, 70, 100])
        ax_rsi.grid(alpha=0.2)
    if ax_vol is not None:
        ax_vol.grid(alpha=0.2)
    return ax_price, ax_rsi, ax_vol


def animate_trades(
    file_path,
    maintain_path,
    main_minutes,
    window,
    interval_ms,
    strategy=Strategy(),
    used_indicators=None,
):
    results = alg.run_backtest(file_path, maintain_path, main_minutes, strategy, used_indicators)
    df = results["df"].copy().reset_index(drop=True)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    trades = _combine_trades(results["position_list"], results["positions_outcomes"], df)

    fig = plt.figure(figsize=(12, 6))
    plt.subplots_adjust(top=0.90, bottom=0.12)
    has_rsi = "RSI" in df.columns
    has_volume = "volume" in df.columns
    ax, rsi_ax, vol_ax = _setup_indicator_axes(fig, has_rsi, has_volume)

    metrics_text = fig.text(
        0.01,
        0.02,
        "",
        ha="left",
        va="bottom",
        fontsize=14,
    )

    pause_ax = fig.add_axes([0.90, 0.01, 0.08, 0.05])
    prev_ax = fig.add_axes([0.80, 0.01, 0.08, 0.05])
    next_ax = fig.add_axes([0.70, 0.01, 0.08, 0.05])
    pause_button = Button(pause_ax, "Pause")
    prev_button = Button(prev_ax, "Prev")
    next_button = Button(next_ax, "Next")
    paused = {"value": False}
    frame_state = {"index": 0}

    def frame(i):
        frame_state["index"] = i
        ax.clear()
        if rsi_ax is not None:
            rsi_ax.clear()
        if vol_ax is not None:
            vol_ax.clear()
        start = max(0, i - window + 1)
        end = i + 1
        view = df.iloc[start:end]
        # Debug prints removed to keep animation clean
        x = list(range(len(view)))
        _draw_candles(
            ax,
            x,
            view["open_bid"].to_numpy(),
            view["high_bid"].to_numpy(),
            view["low_bid"].to_numpy(),
            view["close_bid"].to_numpy(),
        )
        if "MA" in view.columns and not view["MA"].isna().all():
            ax.plot(x, view["MA"].to_numpy(), color="orange", linewidth=1, label="MA")
        if "EMA" in view.columns and not view["EMA"].isna().all():
            ax.plot(x, view["EMA"].to_numpy(), color="purple", linewidth=1, label="EMA")
        if "BB_upper" in view.columns and "BB_lower" in view.columns:
            if not view["BB_upper"].isna().all():
                ax.plot(x, view["BB_upper"].to_numpy(), color="gray", linewidth=1, alpha=0.8, label="BB_upper")
            if not view["BB_lower"].isna().all():
                ax.plot(x, view["BB_lower"].to_numpy(), color="gray", linewidth=1, alpha=0.8, label="BB_lower")
        if "BB_mid" in view.columns and not view["BB_mid"].isna().all():
            ax.plot(x, view["BB_mid"].to_numpy(), color="gray", linewidth=1, alpha=0.6, label="BB_mid")
        if rsi_ax is not None and not view["RSI"].isna().all():
            rsi_ax.plot(x, view["RSI"].to_numpy(), color="teal", linewidth=1, label="RSI")
            rsi_ax.axhline(70, color="firebrick", linestyle="--", linewidth=1)
            rsi_ax.axhline(30, color="seagreen", linestyle="--", linewidth=1)
            rsi_ax.set_ylim(0, 100)
            rsi_ax.set_yticks([0, 30, 70, 100])
            rsi_ax.grid(alpha=0.2)
        if vol_ax is not None and not view["volume"].isna().all():
            colors = ["seagreen" if c >= o else "firebrick" for o, c in zip(view["open_bid"], view["close_bid"])]
            vol_ax.bar(x, view["volume"].to_numpy(), color=colors, alpha=0.5)
        ax.set_xlim(-0.5, max(1, len(view) - 0.5))
        if rsi_ax is not None:
            rsi_ax.set_xlim(-0.5, max(1, len(view) - 0.5))
            rsi_current = df.iloc[i].get("RSI")
            if pd.notna(rsi_current):
                rsi_ax.text(
                    0.99,
                    0.85,
                    f"RSI: {rsi_current:.2f}",
                    transform=rsi_ax.transAxes,
                    ha="right",
                    va="top",
                    fontsize=9,
                )
        if vol_ax is not None:
            vol_ax.set_xlim(-0.5, max(1, len(view) - 0.5))
        view_low = view["low_bid"].min()
        view_high = view["high_bid"].max()
        y_min = float(view_low)
        y_max = float(view_high)

        sltp_vals = []
        for t in trades:
            if t["open_idx"] > i:
                continue
            active_end = i
            if t["close_idx"] is not None and t["close_idx"] <= i:
                active_end = t["close_idx"]
            line_start = max(t["open_idx"], start)
            line_end = min(active_end, end - 1)
            if line_end < start:
                continue
            x0 = line_start - start
            x1 = line_end - start
            ax.hlines(t["sl"], x0, x1, colors="firebrick", linestyles="--", linewidth=1.5)
            ax.hlines(t["tp"], x0, x1, colors="seagreen", linestyles="--", linewidth=1.5)
            ax.hlines(t["entry"], x0, x1, colors="dodgerblue", linestyles="--", linewidth=1.5)
            sltp_vals.extend([t["sl"], t["tp"]])
            if t["open_idx"] >= start and t["open_idx"] < end:
                ax.scatter(t["open_idx"] - start, t["entry"], c="dodgerblue", s=20, zorder=3)
            if t["close_idx"] is not None and t["close_idx"] >= start and t["close_idx"] < end and t["close_idx"] <= i:
                exit_price = t["exit_price"]
                if exit_price is not None:
                    color = "seagreen" if t["result"] == "TP" else "firebrick"
                    ax.scatter(t["close_idx"] - start, exit_price, c=color, s=20, zorder=3)

        if sltp_vals:
            y_min = min(y_min, min(sltp_vals))
            y_max = max(y_max, max(sltp_vals))
        pad = (y_max - y_min) * 0.08 if y_max > y_min else 1.0
        ax.set_ylim(y_min - pad, y_max + pad)

        title_ts = df.iloc[i]["timestamp"]
        ax.set_title(f"{title_ts} | bar {i + 1}/{len(df)}", fontsize=18, pad=20)
        ax.grid(alpha=0.2)
        ax.legend(loc="upper left", fontsize=10)
        balance_now = int(results["balance_list"][i])
        initial_balance = int(results["initial_balance"])
        rel_pct = (balance_now / initial_balance * 100) - 100
        max_balance = max(results["balance_list"][: i + 1])
        min_balance = min(results["balance_list"][: i + 1])
        max_rel = (max_balance / initial_balance * 100) - 100
        min_rel = (min_balance / initial_balance * 100) - 100
        metrics_text.set_text(
            (
                f"Balance: {balance_now} | Change: {rel_pct:.2f}% | "
                f"Max: {max_rel:.2f}% | Min: {min_rel:.2f}%"
            )
        )

    anim = animation.FuncAnimation(fig, frame, frames=len(df), interval=interval_ms, repeat=False)

    def _toggle_pause(_event):
        if paused["value"]:
            anim.event_source.start()
            pause_button.label.set_text("Pause")
        else:
            anim.event_source.stop()
            pause_button.label.set_text("Resume")
        paused["value"] = not paused["value"]

    pause_button.on_clicked(_toggle_pause)

    def _step(delta):
        if not paused["value"]:
            return
        next_idx = max(0, min(len(df) - 1, frame_state["index"] + delta))
        frame_state["index"] = next_idx
        frame(next_idx)
        fig.canvas.draw_idle()

    def _prev(_event):
        _step(-1)

    def _next(_event):
        _step(1)

    prev_button.on_clicked(_prev)
    next_button.on_clicked(_next)
    plt.show()
    return anim


if __name__ == "__main__":
    ma_period, ema_period, bb_period, bb_std, rsi_period = 10, 20, 20, 2, 14
    indicators_parameters = {"MA": f"{ma_period}", "EMA": f"{ema_period}", "BB": f"{bb_period}_{bb_std}", "RSI": f"{rsi_period}"}
    used_indicators = ["RSI", "BB", "MA"]
    indicators_name = "_".join([f"{x}_{indicators_parameters[x]}" for x in used_indicators])
    MAIN_MINUTES = 60
    epic = "USDJPY"

    file_path = f"{epic}_2025-12-01_to_2026-01-01"
    stem = os.path.splitext(file_path)[0]
    maintain_file = f"maintain_{epic}_" + stem.split("_", 1)[1] + ".csv"
    file_path = file_path.split("_", 1)[0] + f"_{MAIN_MINUTES}_" + file_path.split("_", 1)[1]
    file_path = f"{file_path}_{indicators_name}.csv"
    _anim = animate_trades(
        file_path,
        maintain_file,
        main_minutes=60,
        window=40,
        interval_ms=10,
        used_indicators=used_indicators,
        
    )
