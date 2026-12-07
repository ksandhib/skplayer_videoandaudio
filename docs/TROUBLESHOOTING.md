# SK Player Troubleshooting

## Stuttering on 4K HEVC / AV1 Videos
1. Open **Tools -> Preferences -> Video & Hardware**.
2. Set **Hardware Decoding** to **Auto-Safe (Recommended for 4K/8K)** or **D3D11VA Hardware Decode**.
3. Ensure your laptop is plugged into AC power and GPU drivers are up to date.

## Missing Audio or Need Boost Above 100%
- Use the wedge volume meter in the bottom-right corner (drag or scroll up to **400%**).
- Press `Ctrl+Up` or scroll up over the canvas to increase gain.
- Check **Audio -> Audio Device** if switching between headphones, laptop speakers, or HDMI.

## Diagnostic Logs
- Press `Ctrl+M` (**Tools -> Messages**) to inspect live logs.
- Use **Tools -> Preferences -> Windows & Diagnostics -> Export Diagnostics Bundle** to export a `.zip` log report.
