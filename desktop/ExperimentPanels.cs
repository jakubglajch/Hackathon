using System;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Windows.Forms;

namespace QuasarPulse
{
    internal sealed class FilterData
    {
        public int quarter { get; set; }
        public string fits_sha256 { get; set; }
        public double[] time_days { get; set; }
        public double[] original { get; set; }
        public double[][] filtered { get; set; }
        public double[] frequencies { get; set; }
        public int default_bin { get; set; }
    }

    internal sealed class FilterPanel : UserControl
    {
        private readonly GraphCanvas graph = new GraphCanvas { Dock = DockStyle.Fill };
        private readonly TrackBar cutoff = new TrackBar {
            Dock = DockStyle.Fill, Minimum = 0, SmallChange = 1, LargeChange = 1,
            AccessibleName = "Hraničná frekvencia dolnopriepustného filtra"
        };
        private readonly Label summary = new Label { Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft };
        private readonly string target;
        private FilterData data;
        private double residualRange;
        private bool updating;

        internal FilterPanel(Target source)
        {
            target = source.name + " (KIC " + source.kic + ")";
            var layout = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 3 };
            layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 30));
            layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 43));
            layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            layout.Controls.Add(summary, 0, 0);
            layout.Controls.Add(cutoff, 0, 1);
            layout.Controls.Add(graph, 0, 2);
            Controls.Add(layout);
            cutoff.ValueChanged += delegate { if (!updating) UpdateGraph(); };
        }

        internal int ActiveBin { get { return cutoff.Value; } }

        internal void ShowQuarter(Product item)
        {
            if (data != null && data.quarter == item.quarter)
                return;
            FilterData next = Program.ReadJson<FilterData>("FilterQ" + item.quarter + ".json");
            if (next.quarter != item.quarter || next.fits_sha256 != item.sha256 ||
                next.filtered.Length != next.frequencies.Length || next.original.Length != next.time_days.Length ||
                next.filtered.Any(values => values.Length != next.original.Length))
                throw new InvalidDataException("Filter sa nezhoduje s overeným úsekom " + item + ".");
            data = next;
            residualRange = 100 * data.filtered.Max(series => data.original.Zip(
                series, (original, filtered) => Math.Abs(original - filtered)).Max());
            updating = true;
            cutoff.Maximum = data.frequencies.Length - 1;
            cutoff.TickFrequency = Math.Max(1, cutoff.Maximum / 8);
            cutoff.Value = data.default_bin;
            updating = false;
            UpdateGraph();
        }

        private void UpdateGraph()
        {
            int bin = cutoff.Value;
            double frequency = data.frequencies[bin];
            string scale = bin == 0 ? "priemer úseku" :
                bin == cutoff.Maximum ? "všetky koše" : string.Format("časové škály od {0:F2} d", 1 / frequency);
            summary.Text = string.Format("Hraničná frekvencia {0:F3} d⁻¹  ·  koše {1}/{2}  ·  {3}",
                frequency, bin + 1, data.frequencies.Length, scale);
            double[] original = data.original.Select(value => 100 * value).ToArray();
            double[] filtered = data.filtered[bin].Select(value => 100 * value).ToArray();
            double[] difference = original.Zip(filtered, (left, right) => left - right).ToArray();
            graph.ShowPlots(string.Format("Kepler Q{0} · hranica {1:F3} d⁻¹", data.quarter, frequency),
                string.Format("MAST · Kepler · {0} · Q{1} · SHA-256 {2}",
                              target, data.quarter, data.fits_sha256.Substring(0, 8)),
                new GraphPlot {
                    Title = "Svetelná krivka pred a po filtri",
                    X = data.time_days,
                    XLabel = "Čas od začiatku úseku [d]",
                    YLabel = "Relatívna jasnosť [%]",
                    Series = new[] {
                        new GraphSeries("Pripravený úsek", original, GraphCanvas.Muted),
                        new GraphSeries("Po filtri", filtered, GraphCanvas.Amber, 2.3f)
                    }
                },
                new GraphPlot {
                    Title = "Odstránená zložka",
                    X = data.time_days,
                    XLabel = "Čas od začiatku úseku [d]",
                    YLabel = "Rozdiel [p. b.]",
                    ZeroLine = true,
                    SymmetricRange = residualRange,
                    Series = new[] { new GraphSeries("Pripravený mínus filtrovaný úsek", difference, GraphCanvas.Blue) }
                });
        }

        internal void SavePng(Stream output)
        {
            graph.SavePng(output);
        }

        internal void Verify(Product item)
        {
            ShowQuarter(item);
            int remembered = cutoff.Value;
            cutoff.Value = 0;
            if (!summary.Text.Contains("priemer úseku"))
                throw new InvalidOperationException("Dolná hranica filtra sa nezobrazuje.");
            cutoff.Value = cutoff.Maximum;
            if (!summary.Text.Contains("všetky koše"))
                throw new InvalidOperationException("Horná hranica filtra sa nezobrazuje.");
            cutoff.Value = remembered;
        }
    }
}
