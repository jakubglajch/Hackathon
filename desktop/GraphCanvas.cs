using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Windows.Forms;

namespace QuasarPulse
{
    internal sealed class GraphSeries
    {
        internal readonly string Label;
        internal readonly double[] Values;
        internal readonly Color Color;
        internal readonly float Width;

        internal GraphSeries(string label, double[] values, Color color, float width = 1.55f)
        {
            Label = label;
            Values = values;
            Color = color;
            Width = width;
        }
    }

    internal sealed class GraphPlot
    {
        internal string Title;
        internal string XLabel;
        internal string YLabel;
        internal double[] X;
        internal GraphSeries[] Series;
        internal bool ZeroLine;
        internal double SymmetricRange;
    }

    internal sealed class GraphCanvas : Control
    {
        internal static readonly Color Night = Color.FromArgb(11, 17, 28);
        internal static readonly Color Surface = Color.FromArgb(23, 31, 48);
        internal static readonly Color Ink = Color.FromArgb(236, 244, 252);
        internal static readonly Color Muted = Color.FromArgb(171, 192, 217);
        internal static readonly Color Blue = Color.FromArgb(117, 217, 232);
        internal static readonly Color Amber = Color.FromArgb(255, 174, 105);
        private GraphPlot[] plots = new GraphPlot[0];
        private string heading = "";
        private string footer = "";

        internal GraphCanvas()
        {
            DoubleBuffered = true;
            ResizeRedraw = true;
            BackColor = Night;
        }

        internal void ShowPlots(string title, string source, params GraphPlot[] panels)
        {
            heading = title;
            footer = source;
            plots = panels;
            AccessibleName = title;
            Invalidate();
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            Draw(e.Graphics, ClientRectangle);
        }

        internal void SavePng(Stream output)
        {
            using (var bitmap = new Bitmap(1440, 670))
            using (Graphics graphics = Graphics.FromImage(bitmap))
            {
                Draw(graphics, new Rectangle(0, 0, bitmap.Width, bitmap.Height));
                bitmap.Save(output, ImageFormat.Png);
            }
        }

        private void Draw(Graphics graphics, Rectangle bounds)
        {
            graphics.Clear(Night);
            if (plots.Length == 0)
                return;
            graphics.SmoothingMode = SmoothingMode.AntiAlias;
            float s = graphics.DpiX / 96f;
            using (var baseFont = new Font("Segoe UI", 9.5f))
            using (var titleFont = new Font("Segoe UI", 12, FontStyle.Bold))
            using (var ink = new SolidBrush(Ink))
            using (var muted = new SolidBrush(Muted))
            {
                graphics.DrawString(heading, titleFont, ink, 10 * s, 9 * s);
                float y = 35 * s;
                float width = (bounds.Width - 16 * s) / plots.Length;
                for (int i = 0; i < plots.Length; i++)
                    DrawPlot(graphics, new RectangleF(8 * s + i * width, y, width, bounds.Height - y - 28 * s),
                             plots[i], baseFont, titleFont, ink, muted, s);
                graphics.DrawString(footer, baseFont, muted, 10 * s, bounds.Height - 23 * s);
            }
        }

        private static void DrawPlot(Graphics graphics, RectangleF bounds, GraphPlot plot, Font font,
                                     Font title, Brush ink, Brush muted, float scale)
        {
            var graph = new RectangleF(bounds.Left + 63 * scale, bounds.Top + 57 * scale,
                bounds.Width - 84 * scale, bounds.Height - 91 * scale);
            if (graph.Width < 30 || graph.Height < 30)
                return;
            double low = plot.Series.Min(series => series.Values.Min());
            double high = plot.Series.Max(series => series.Values.Max());
            if (plot.ZeroLine)
            {
                high = Math.Max(plot.SymmetricRange, Math.Max(Math.Abs(low), Math.Abs(high)));
                low = -high;
            }
            double padding = high > low ? (high - low) * 0.06 : Math.Max(Math.Abs(high) * 0.08, 0.01);
            low -= padding;
            high += padding;
            double start = plot.X[0];
            double end = plot.X[plot.X.Length - 1];
            float legendX = bounds.Left + 6 * scale;
            graphics.DrawString(plot.Title, title, ink, legendX, bounds.Top);
            foreach (GraphSeries series in plot.Series)
            {
                using (var symbol = new SolidBrush(series.Color))
                    graphics.FillRectangle(symbol, legendX, bounds.Top + 25 * scale, 8 * scale, 8 * scale);
                graphics.DrawString(series.Label, font, muted, legendX + 12 * scale, bounds.Top + 20 * scale);
                legendX += graphics.MeasureString(series.Label, font).Width + 26 * scale;
            }
            graphics.DrawString(plot.YLabel, font, muted, bounds.Left + 5 * scale, graph.Top - 17 * scale);
            using (var grid = new Pen(Color.FromArgb(45, 59, 79)))
            using (var axis = new Pen(Color.FromArgb(107, 129, 154)))
            {
                const int ticks = 4;
                for (int tick = 0; tick <= ticks; tick++)
                {
                    float fraction = (float)tick / ticks;
                    float x = graph.Left + fraction * graph.Width;
                    float y = graph.Bottom - fraction * graph.Height;
                    graphics.DrawLine(grid, graph.Left, y, graph.Right, y);
                    string xText = (start + fraction * (end - start)).ToString("G4");
                    string yText = (low + fraction * (high - low)).ToString("G4");
                    graphics.DrawString(xText, font, muted, x - graphics.MeasureString(xText, font).Width / 2, graph.Bottom + 3);
                    graphics.DrawString(yText, font, muted, graph.Left - graphics.MeasureString(yText, font).Width - 4,
                                        y - 8 * scale);
                }
                graphics.DrawRectangle(axis, graph.X, graph.Y, graph.Width, graph.Height);
                if (plot.ZeroLine)
                {
                    float zero = graph.Bottom + (float)(low / (high - low)) * graph.Height;
                    using (var baseline = new Pen(Muted) { DashStyle = DashStyle.Dash })
                        graphics.DrawLine(baseline, graph.Left, zero, graph.Right, zero);
                }
            }
            graphics.DrawString(plot.XLabel, font, muted, graph.Right - graphics.MeasureString(plot.XLabel, font).Width,
                                graph.Bottom + 19 * scale);

            GraphicsState old = graphics.Save();
            graphics.SetClip(graph);
            foreach (GraphSeries series in plot.Series)
            {
                var points = new PointF[plot.X.Length];
                for (int index = 0; index < points.Length; index++)
                    points[index] = new PointF(
                        graph.Left + (float)((plot.X[index] - start) / (end - start)) * graph.Width,
                        graph.Bottom - (float)((series.Values[index] - low) / (high - low)) * graph.Height);
                using (var pen = new Pen(series.Color, series.Width))
                    graphics.DrawLines(pen, points);
            }
            graphics.Restore(old);
        }
    }
}
