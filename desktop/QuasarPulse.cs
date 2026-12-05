using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Web.Script.Serialization;
using System.Windows.Forms;

namespace QuasarPulse
{
    internal sealed class Audit
    {
        public Target target { get; set; }
        public Product[] products { get; set; }
    }

    internal sealed class Target
    {
        public string name { get; set; }
        public int kic { get; set; }
    }

    internal sealed class Product
    {
        public string sha256 { get; set; }
        public int quarter { get; set; }
        public int total { get; set; }

        public override string ToString()
        {
            return "Kepler Q" + quarter;
        }
    }

    internal sealed class Segment
    {
        public int quarter { get; set; }
        public string fits_sha256 { get; set; }
        public int bjd_reference { get; set; }
        public int segment_count { get; set; }
        public double start_bkjd { get; set; }
        public double end_bkjd { get; set; }
        public double span_days { get; set; }
    }

    internal sealed class Transform
    {
        public int quarter { get; set; }
        public string fits_sha256 { get; set; }
        public string graph_name { get; set; }
        public int sample_count { get; set; }
        public double nyquist { get; set; }
        public double resolution { get; set; }
        public double max_dft_error { get; set; }
        public double max_scipy_error { get; set; }

    }

    internal sealed class ReleaseEvidence
    {
        public int passes { get; set; }
        public int files { get; set; }
        public int fresh_archive_matches { get; set; }
    }

    internal sealed class Comparison
    {
        public int passes { get; set; }
        public ComparisonRecord[] records { get; set; }
        public AveragedComparison averaged { get; set; }
    }

    internal sealed class AveragedComparison
    {
        public int passes { get; set; }
        public AveragedWindow rectangular { get; set; }
    }

    internal sealed class AveragedWindow
    {
        public Dictionary<string, ChartAsset> images { get; set; }
        public Dictionary<string, AveragedDataset> datasets { get; set; }
        public Dictionary<string, AveragedContrast> contrasts { get; set; }
    }

    internal sealed class AveragedDataset
    {
        public int m { get; set; }
    }

    internal sealed class AveragedContrast
    {
        public double? separation_sigma { get; set; }
        public bool interpretable { get; set; }
    }

    internal sealed class ChartAsset
    {
        public string graph_name { get; set; }
    }

    internal sealed class ComparisonRecord
    {
        public int sector { get; set; }
        public int kepler_quarter { get; set; }
        public string method { get; set; }
        public double match_seconds { get; set; }
        public Dictionary<string, ChartAsset> images { get; set; }
        public Dictionary<string, ComparisonLogFit> log_fits { get; set; }
        public ComparisonColumn kepler_full { get; set; }
        public ComparisonColumn tess_full { get; set; }
        public ComparisonColumn kepler_matched { get; set; }
        public ComparisonColumn tess_matched { get; set; }

        public override string ToString()
        {
            return "TESS S" + sector;
        }
    }

    internal sealed class ComparisonColumn
    {
        public double duration_days { get; set; }
        public double resolution { get; set; }
        public double nyquist { get; set; }
    }

    internal sealed class ComparisonLogFit
    {
        public double minimum_frequency { get; set; }
        public double maximum_frequency { get; set; }
        public LogLine kepler { get; set; }
        public LogLine tess { get; set; }
    }

    internal sealed class LogLine
    {
        public double slope { get; set; }
        public double slope_stderr { get; set; }
    }

    internal static class Program
    {
        internal const string Title = "Fourierova analýza optickej variability Zw 229-15 (Kepler) a 3C 273 (TESS)";

        [DllImport("user32.dll")]
        private static extern bool IsProcessDPIAware();

        [STAThread]
        private static int Main(string[] args)
        {
            bool testing = args.Contains("--self-test");
            try
            {
                CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo("sk-SK");
                if (testing && !IsProcessDPIAware())
                    throw new InvalidDataException("Windows nenačítal nastavenie škálovania DPI.");
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                Audit audit = ReadJson<Audit>("provenance.json");
                Segment[] segments = ReadJson<Segment[]>("segments.json");
                Transform[] real = ReadJson<Transform[]>("fourier.json");
                ReleaseEvidence evidence = ReadJson<ReleaseEvidence>("release-audit.json");
                Mathematics math = ReadJson<Mathematics>("mathematics.json");
                Comparison comparison = ReadJson<Comparison>("comparison.json");
                using (var window = new MainWindow(audit, segments, real, evidence, math, comparison))
                {
                    if (testing)
                        window.VerifyViews();
                    else
                        Application.Run(window);
                }
                return 0;
            }
            catch (Exception error)
            {
                if (testing)
                    Console.Error.WriteLine(error);
                else
                    MessageBox.Show(error.Message, Title, MessageBoxButtons.OK, MessageBoxIcon.Error);
                return 1;
            }
        }

        internal static T ReadJson<T>(string name)
        {
            using (var reader = new StreamReader(OpenResource(name)))
                return new JavaScriptSerializer().Deserialize<T>(reader.ReadToEnd());
        }

        internal static Stream OpenResource(string name)
        {
            Stream stream = Assembly.GetExecutingAssembly().GetManifestResourceStream(name);
            if (stream == null)
                throw new InvalidDataException("Aplikácii chýba dátový súbor " + name + ".");
            return stream;
        }
    }

    internal sealed class MainWindow : Form
    {
        private enum View { Comparison, Fourier, Mathematics, Prepared, Raw }

        internal static readonly Color Background = StudioTheme.Canvas;
        internal static readonly Color Surface = StudioTheme.Surface;
        internal static readonly Color Ink = StudioTheme.Ink;
        private static readonly Color Muted = StudioTheme.Muted;
        internal static readonly Color Accent = StudioTheme.Accent;

        private readonly ComboBox quarters = new ComboBox();
        private readonly ComboBox sharedQuarters = new ComboBox();
        private readonly ComboBox comparisonMode = new ComboBox();
        private readonly CheckBox matchedTime = new CheckBox { Text = "Rovnaká dĺžka T", AutoSize = true, Checked = true };
        private readonly CheckBox logPower = new CheckBox { Text = "log P / log f", AccessibleName = "Graf log výkonu proti log frekvencii" };
        private readonly CheckBox lightCurves = new CheckBox { Text = "Svetelné krivky", AutoSize = true };
        private readonly PictureBox chart = new SharpPicture();
        private readonly Label caption = new Label();
        private readonly Label comparisonConclusion = new Label {
            Name = "comparisonConclusion", AutoSize = true, Dock = DockStyle.Fill,
            ForeColor = Ink, BackColor = Surface, Padding = new Padding(10, 7, 10, 7),
            Margin = new Padding(0, 5, 0, 0), Visible = false,
            AccessibleName = "Záver porovnania spektier"
        };
        private readonly Label subtitle = MakeLabel("", 10, Muted, FontStyle.Regular);
        private readonly Label status = MakeLabel("", 10, Accent, FontStyle.Regular);
        private readonly Panel content = new Panel();
        private readonly StudioButton curveTab = new StudioButton("Pripravená krivka", 137);
        private readonly StudioButton rawTab = new StudioButton("Surová krivka", 113);
        private readonly StudioButton fftTab = new StudioButton("Fourierova analýza", 145);
        private readonly StudioButton mathTab = new StudioButton("Matematika", 103);
        private readonly StudioButton compareTab = new StudioButton("Porovnanie", 132);
        private readonly StudioButton fullScreenButton = new StudioButton("Celá obrazovka", 146);
        private readonly Dictionary<int, Segment> segments;
        private readonly Dictionary<int, Transform> realSpectra;
        private readonly string targetCaption;
        private readonly Comparison comparison;
        private readonly MathematicsPanel mathematics;
        private const float HeaderHeight = 61;
        private const float OptionsHeight = 42;
        private const float StatusHeight = 29;
        private readonly RowStyle headerHeight = new RowStyle(SizeType.Absolute, HeaderHeight);
        private readonly RowStyle optionsHeight = new RowStyle(SizeType.Absolute, OptionsHeight);
        private readonly RowStyle statusHeight = new RowStyle(SizeType.Absolute, StatusHeight);
        private View view;
        private bool fullScreen;
        private Rectangle windowedBounds;
        private Size windowedMinimumSize;
        private FormBorderStyle windowedBorder;
        private FormWindowState windowedState;

        private Product SelectedProduct { get { return (Product)quarters.SelectedItem; } }
        private bool UseAveraged { get { return comparisonMode.SelectedIndex == 0; } }

        internal MainWindow(Audit audit, Segment[] prepared, Transform[] real, ReleaseEvidence evidence,
                            Mathematics math, Comparison comparisonData)
        {
            segments = prepared.ToDictionary(segment => segment.quarter);
            realSpectra = real.ToDictionary(spectrum => spectrum.quarter);
            comparison = comparisonData;
            if (evidence.passes < 10 || evidence.files != audit.products.Length
                || evidence.fresh_archive_matches != evidence.files)
                throw new InvalidDataException("Vydanie nemá úplné overenie dát MAST.");
            if (comparison.passes < 10 || comparison.records.Length == 0 ||
                comparison.averaged == null || comparison.averaged.passes < 10)
                throw new InvalidDataException("Porovnanie nemá úplné overenie oboch cieľov.");
            targetCaption = audit.target.name + "  ·  KIC " + audit.target.kic + "  ·  Kepler / MAST";
            SuspendLayout();
            Text = Program.Title;
            StartPosition = FormStartPosition.CenterScreen;
            Size = new Size(1180, 790);
            MinimumSize = new Size(870, 545);
            AutoScaleDimensions = new SizeF(96f, 96f);
            AutoScaleMode = AutoScaleMode.Dpi;
            Font = new Font("Segoe UI", 10);
            ForeColor = Ink;
            BackColor = Background;
            mathematics = new MathematicsPanel(math) { Dock = DockStyle.Fill };

            var layout = new TableLayoutPanel {
                Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 7, Padding = new Padding(23, 12, 23, 8)
            };
            layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            layout.RowStyles.Add(headerHeight);
            layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 44));
            layout.RowStyles.Add(optionsHeight);
            layout.RowStyles.Add(statusHeight);
            layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 30));
            Controls.Add(layout);

            layout.Controls.Add(CreateHeader(), 0, 0);
            layout.Controls.Add(CreateNavigation(), 0, 1);
            var filters = new FlowLayoutPanel {
                Dock = DockStyle.Fill, WrapContents = false, BackColor = Surface,
                Padding = new Padding(7, 3, 5, 0), Margin = new Padding(0, 2, 0, 0)
            };
            SetSelector(quarters, 119, "Štvrťrok Kepler");
            SetSelector(sharedQuarters, 119, "Sektor TESS");
            SetSelector(comparisonMode, 204, "Režim spektra");
            comparisonMode.Items.AddRange(new[] { "Spriemerované spektrá", "Jeden úsek" });
            comparisonMode.SelectedIndex = 0;
            foreach (CheckBox toggle in new[] { matchedTime, logPower, lightCurves })
            {
                toggle.Font = Font;
                StudioTheme.StyleToggle(toggle);
            }
            filters.Controls.AddRange(new Control[] {
                quarters, sharedQuarters, comparisonMode, matchedTime, logPower, lightCurves
            });
            layout.Controls.Add(filters, 0, 2);
            status.Margin = new Padding(2, 0, 0, 0);
            layout.Controls.Add(status, 0, 3);

            content.Dock = DockStyle.Fill;
            content.BackColor = StudioTheme.Stroke;
            content.Padding = new Padding(1);
            content.Margin = Padding.Empty;
            chart.Dock = DockStyle.Fill;
            chart.SizeMode = PictureBoxSizeMode.Zoom;
            chart.BackColor = Background;
            chart.AccessibleName = "Surová svetelná krivka SAP";
            content.Controls.AddRange(new Control[] { chart, mathematics });
            layout.Controls.Add(content, 0, 4);
            layout.Controls.Add(comparisonConclusion, 0, 5);
            content.SizeChanged += delegate {
                if (comparisonConclusion.MaximumSize.Width != content.Width)
                    comparisonConclusion.MaximumSize = new Size(content.Width, 0);
            };

            caption.Dock = DockStyle.Fill;
            caption.TextAlign = ContentAlignment.MiddleLeft;
            caption.ForeColor = Muted;
            caption.AutoEllipsis = true;
            caption.Margin = new Padding(2, 0, 0, 0);
            layout.Controls.Add(CreateFooter(), 0, 6);

            curveTab.Click += delegate { SwitchView(View.Prepared); };
            rawTab.Click += delegate { SwitchView(View.Raw); };
            fftTab.Click += delegate { SwitchView(View.Fourier); };
            mathTab.Click += delegate { SwitchView(View.Mathematics); };
            compareTab.Click += delegate { SwitchView(View.Comparison); };
            quarters.SelectedIndexChanged += delegate { UpdateProduct(); };
            sharedQuarters.SelectedIndexChanged += delegate { if (view == View.Comparison) UpdateProduct(); };
            comparisonMode.SelectedIndexChanged += delegate { UpdateProduct(); };
            matchedTime.CheckedChanged += delegate { UpdateProduct(); };
            logPower.CheckedChanged += delegate { UpdateProduct(); };
            lightCurves.CheckedChanged += delegate { UpdateProduct(); };
            quarters.Items.AddRange(audit.products.OrderBy(item => item.quarter).ToArray());
            if (quarters.Items.Count == 0)
                throw new InvalidDataException("Aplikácia neobsahuje overené FITS dáta.");
            sharedQuarters.Items.AddRange(comparison.records.OrderBy(record => record.sector).ToArray());
            sharedQuarters.SelectedIndex = 0;
            quarters.SelectedIndex = 0;
            SwitchView(View.Comparison);
            ResumeLayout(true);
            Shown += delegate {
                Rectangle workArea = Screen.FromControl(this).WorkingArea;
                Size = new Size(Math.Min(Width, workArea.Width), Math.Min(Height, workArea.Height));
                Location = new Point(workArea.Left + (workArea.Width - Width) / 2,
                                     workArea.Top + (workArea.Height - Height) / 2);
            };
        }

        private Control CreateHeader()
        {
            var header = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 2,
                Margin = new Padding(0, 0, 0, 4) };
            header.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 56));
            header.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            header.RowStyles.Add(new RowStyle(SizeType.Percent, 65));
            header.RowStyles.Add(new RowStyle(SizeType.Percent, 35));
            var mark = new OrbitMark { Dock = DockStyle.Fill, Margin = new Padding(0, 3, 8, 3) };
            header.Controls.Add(mark, 0, 0);
            header.SetRowSpan(mark, 2);
            header.Controls.Add(MakeLabel(Program.Title, 15, Ink, FontStyle.Bold), 1, 0);
            header.Controls.Add(subtitle, 1, 1);
            return header;
        }

        private Control CreateNavigation()
        {
            StudioButton[] tabs = { compareTab, fftTab, curveTab, rawTab, mathTab };
            var navigation = new TableLayoutPanel { Dock = DockStyle.Fill, RowCount = 1,
                ColumnCount = tabs.Length, Margin = new Padding(0, 4, 0, 3) };
            navigation.RowStyles.Add(new RowStyle(SizeType.Percent, 100f));
            for (int index = 0; index < tabs.Length; index++)
            {
                navigation.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100f / tabs.Length));
                tabs[index].Dock = DockStyle.Fill;
                navigation.Controls.Add(tabs[index], index, 0);
            }
            return navigation;
        }

        private Control CreateFooter()
        {
            var footer = new TableLayoutPanel {
                Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 1, Margin = Padding.Empty
            };
            footer.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100f));
            footer.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 146f));
            footer.RowStyles.Add(new RowStyle(SizeType.Percent, 100f));
            footer.Controls.Add(caption, 0, 0);
            fullScreenButton.Dock = DockStyle.Fill;
            fullScreenButton.Margin = new Padding(6, 2, 0, 0);
            fullScreenButton.AccessibleName = "Celá obrazovka (F11)";
            fullScreenButton.Click += delegate { SetFullScreen(!fullScreen); };
            footer.Controls.Add(fullScreenButton, 1, 0);
            return footer;
        }

        protected override bool ProcessCmdKey(ref Message msg, Keys keyData)
        {
            if (keyData == Keys.F11 || (keyData == Keys.Escape && fullScreen))
            {
                SetFullScreen(!fullScreen);
                return true;
            }
            return base.ProcessCmdKey(ref msg, keyData);
        }

        private void SetFullScreen(bool enabled)
        {
            SuspendLayout();
            if (enabled)
            {
                Rectangle monitor = Screen.FromControl(this).Bounds;
                windowedState = WindowState;
                windowedBounds = WindowState == FormWindowState.Normal ? Bounds : RestoreBounds;
                windowedBorder = FormBorderStyle;
                windowedMinimumSize = MinimumSize;
                WindowState = FormWindowState.Normal;
                MinimumSize = Size.Empty;
                FormBorderStyle = FormBorderStyle.None;
                Bounds = monitor;
            }
            else
            {
                FormBorderStyle = windowedBorder;
                MinimumSize = windowedMinimumSize;
                Bounds = windowedBounds;
                WindowState = windowedState;
            }
            fullScreen = enabled;
            fullScreenButton.Text = enabled ? "Späť do okna" : "Celá obrazovka";
            fullScreenButton.AccessibleName = enabled ? "Späť do okna (Esc)" : "Celá obrazovka (F11)";
            fullScreenButton.Active = enabled;
            ResumeLayout(true);
        }

        private static void SetSelector(ComboBox selector, int width, string label)
        {
            selector.Width = width;
            selector.Margin = new Padding(0, 2, 3, 0);
            selector.DropDownStyle = ComboBoxStyle.DropDownList;
            selector.BackColor = Surface;
            selector.ForeColor = Ink;
            selector.AccessibleName = label;
            StudioTheme.StyleSelector(selector);
        }

        private static Label MakeLabel(string text, int size, Color color, FontStyle style)
        {
            return new Label {
                Text = text, Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft,
                Font = new Font("Segoe UI", size, style), ForeColor = color, AutoEllipsis = true
            };
        }

        private void SwitchView(View selected)
        {
            view = selected;
            subtitle.Text = view == View.Comparison ? "Porovnanie vybraných pozorovacích úsekov"
                : view == View.Mathematics ? "Vzorce a interpretácia Fourierovej analýzy" : targetCaption;
            chart.Visible = view != View.Mathematics;
            mathematics.Visible = view == View.Mathematics;
            float scale = headerHeight.Height / HeaderHeight;
            optionsHeight.Height = view == View.Mathematics ? 0 : OptionsHeight * scale;
            statusHeight.Height = view == View.Mathematics ? 0 : StatusHeight * scale;
            quarters.Visible = view != View.Mathematics && view != View.Comparison;
            sharedQuarters.Visible = view == View.Comparison;
            Highlight(curveTab, view == View.Prepared);
            Highlight(rawTab, view == View.Raw);
            Highlight(fftTab, view == View.Fourier);
            Highlight(mathTab, view == View.Mathematics);
            Highlight(compareTab, view == View.Comparison);
            UpdateProduct();
        }

        private static void Highlight(StudioButton button, bool active)
        {
            button.Active = active;
        }

        private string ChartName(Product item)
        {
            if (view == View.Comparison)
                return "Pair_" + SelectedComparisonImage().graph_name;
            if (view == View.Fourier)
                return "F_" + SelectedTransform().graph_name;
            return (view == View.Prepared ? "PreparedQ" : "Q") + item.quarter + ".png";
        }

        private ComparisonRecord SelectedComparison()
        {
            return (ComparisonRecord)sharedQuarters.SelectedItem;
        }

        private ChartAsset SelectedComparisonImage()
        {
            if (UseAveraged)
                return comparison.averaged.rectangular.images["s" + SelectedComparison().sector];
            string duration = matchedTime.Checked ? "matched" : "full";
            return SelectedComparison().images[lightCurves.Checked ? "curve" : logPower.Checked ? "log_" + duration : duration];
        }

        private void UpdateAveraged(ComparisonRecord pair)
        {
            string key = "s" + pair.sector;
            AveragedWindow window = comparison.averaged.rectangular;
            LoadChart(ChartName(SelectedProduct), "Spriemerované spektrá s vyznačenou hladinou šumu");
            status.Text = string.Format("Kepler: {0} úsekov  ·  TESS S{1}: {2} úsekov",
                window.datasets["kepler"].m, pair.sector, window.datasets[key].m);
            comparisonConclusion.Text = DescribeAveragedComparison(window.contrasts[key]);
            caption.Text = "Úseky po približne jednom dni  ·  Prerušované čiary ukazujú hladinu šumu.";
        }

        private static string DescribeAveragedComparison(AveragedContrast contrast)
        {
            if (!contrast.interpretable || !contrast.separation_sigma.HasValue)
                return "Neistota sklonu je príliš veľká na spoľahlivé porovnanie.";
            return string.Format("Rozdiel sklonov zodpovedá približne {0:F1}-násobku jeho neistoty.",
                contrast.separation_sigma.Value);
        }

        private void LoadChart(string name, string accessibleName)
        {
            Image previous = chart.Image;
            using (Stream stream = Program.OpenResource(name))
            using (Image image = Image.FromStream(stream))
                chart.Image = new Bitmap(image);
            if (previous != null)
                previous.Dispose();
            chart.AccessibleName = accessibleName;
        }

        private Transform SelectedTransform()
        {
            return realSpectra[SelectedProduct.quarter];
        }

        private static string FormatMetrics(Transform item)
        {
            return string.Format("Δ DFT {0:E1}  ·  Δ SciPy {1:E1}",
                item.max_dft_error, item.max_scipy_error);
        }

        private void UpdateProduct()
        {
            if (SelectedProduct == null)
                return;
            Product item = SelectedProduct;
            bool isComparison = view == View.Comparison;
            comparisonMode.Visible = isComparison;
            matchedTime.Visible = logPower.Visible = lightCurves.Visible = isComparison && !UseAveraged;
            bool showConclusion = isComparison && (UseAveraged || !lightCurves.Checked);
            comparisonConclusion.Visible = showConclusion;
            if (!showConclusion)
                comparisonConclusion.Text = string.Empty;
            if (view == View.Comparison)
            {
                ComparisonRecord pair = SelectedComparison();
                if (UseAveraged)
                {
                    UpdateAveraged(pair);
                    return;
                }
                matchedTime.Enabled = logPower.Enabled = !lightCurves.Checked;
                LoadChart(ChartName(item), lightCurves.Checked ? "Svetelné krivky oboch objektov" : logPower.Checked ?
                          "Logaritmus výkonovej hustoty a frekvencie s priamkami najmenších štvorcov" :
                          "Spoločný logaritmický graf spektier Keplera a TESS");
                status.Text = string.Format("Kepler Q{0}  ·  TESS S{1} / {2}  ·  Oba vstupy overené {3}×",
                    pair.kepler_quarter, pair.sector, pair.method, comparison.passes);
                var kepler = matchedTime.Checked ? pair.kepler_matched : pair.kepler_full;
                var tess = matchedTime.Checked ? pair.tess_matched : pair.tess_full;
                if (showConclusion)
                    comparisonConclusion.Text = logPower.Checked
                        ? DescribeLogFit(pair.log_fits[matchedTime.Checked ? "matched" : "full"])
                        : DescribeComparison(pair.sector, kepler, tess, matchedTime.Checked);
                caption.Text = lightCurves.Checked ? "Oranžová označuje najdlhší súvislý úsek každého objektu." :
                    string.Format("Kepler T {0:F4} d, Δf {1:F3} d⁻¹  |  TESS T {2:F4} d, Δf {3:F3} d⁻¹",
                        kepler.duration_days, kepler.resolution, tess.duration_days, tess.resolution) +
                    (matchedTime.Checked ? string.Format("  |  Rozdiel dĺžok {0:F1} s", pair.match_seconds) : "");
                return;
            }
            if (view == View.Mathematics)
            {
                status.Text = "Vyber tému";
                caption.Text = "Zdroj vzorcov a vysvetlení  ·  MATH.md";
                return;
            }
            Segment segment = segments[item.quarter];
            if (segment.fits_sha256 != item.sha256)
                throw new InvalidDataException("Nezhodný zdroj pripravených dát pre " + item + ".");
            if (view == View.Fourier)
            {
                Transform spectrum = SelectedTransform();
                if (spectrum.fits_sha256 != item.sha256)
                    throw new InvalidDataException("Zdroj spektra sa nezhoduje s FITS pre " + item + ".");
                LoadChart(ChartName(item), "Amplitúda a výkon z pôvodných meraní Keplera");
                status.Text = string.Format("{0}  ·  N = {1}  ·  Nyquist {2:F2} d⁻¹  ·  Rozlíšenie {3:F3} d⁻¹",
                    item, spectrum.sample_count, spectrum.nyquist, spectrum.resolution);
                caption.Text = FormatMetrics(spectrum);
                return;
            }

            LoadChart(ChartName(item), view == View.Prepared ?
                "Pripravená svetelná krivka so zvýrazneným úsekom" : "Surová svetelná krivka SAP");
            status.Text = view == View.Prepared ? "Oranžová označuje najdlhší súvislý úsek pre FFT" : "Pôvodné merania SAP";

            caption.Text = view == View.Prepared
                ? string.Format("Úsek  {0:N0} bodov  ·  {1:F2} d  ·  BJD − {2}: {3:F4} až {4:F4}",
                    segment.segment_count, segment.span_days, segment.bjd_reference,
                    segment.start_bkjd, segment.end_bkjd)
                : string.Format("Zdroj  MAST  ·  {0}  ·  SHA-256 {1}  ·  {2:N0} riadkov vo FITS",
                    item, item.sha256.Substring(0, 8), item.total);
        }

        private static string DescribeComparison(int sector, ComparisonColumn kepler, ComparisonColumn tess, bool matched)
        {
            // These observations describe the plotted spectra for the audited sectors.
            string observation = "";
            if (sector == 46)
                observation = " Krivky sa miestami križujú.";
            if (sector == 91)
                observation = " Spektrum 3C 273 je vo veľkej časti pásma vyššie.";

            string duration = matched
                ? string.Format("Oba úseky majú približne {0:F2} dňa.", kepler.duration_days)
                : "Kepler a TESS majú rôzne dĺžky úsekov aj frekvenčné rozlíšenie.";
            return string.Format(
                "V spoločnom pásme približne {0:F2}–{1:F2} d⁻¹ majú obe spektrá vyššiu výkonovú hustotu " +
                "pri nižších frekvenciách.{2}\n{3} Kadencie, optické pásma a epochy merania sa líšia. " +
                "Vplyv hmotnosti čiernej diery zostáva otvorený.",
                Math.Max(kepler.resolution, tess.resolution), Math.Min(kepler.nyquist, tess.nyquist),
                observation, duration);
        }

        private static string DescribeLogFit(ComparisonLogFit fit)
        {
            return string.Format(
                "Pásmo {0:F2}–{1:F2} d⁻¹. Zw 229-15 má {2} a 3C 273 má {3}.\n" +
                "± je formálna štandardná chyba sklonu. Rozptyl bodov zahŕňa aj merací šum.",
                fit.minimum_frequency, fit.maximum_frequency, FormatSlope(fit.kepler), FormatSlope(fit.tess));
        }

        private static string FormatSlope(LogLine line)
        {
            return string.Format("A = {0:F2} ± {1:F2}", line.slope, line.slope_stderr);
        }

        internal void VerifyViews()
        {
            if (!UseAveraged || chart.Image == null ||
                SelectedComparisonImage() != comparison.averaged.rectangular.images["s46"])
                throw new InvalidDataException("Aplikácia neotvorila predvolené spriemerované spektrá S46.");
            VerifyFullScreen();
            for (int index = 0; index < quarters.Items.Count; index++)
            {
                quarters.SelectedIndex = index;
                Product item = SelectedProduct;
                SwitchView(View.Raw);
                if (chart.Image == null || chart.Image.Width <= 0 ||
                    !caption.Text.Contains(item.sha256.Substring(0, 8)))
                    throw new InvalidDataException("Surová krivka chýba pre " + item + ".");
                SwitchView(View.Prepared);
                if (chart.Image == null || chart.Image.Width <= 0 ||
                    !caption.Text.Contains(segments[item.quarter].segment_count.ToString("N0")))
                    throw new InvalidDataException("Úsek chýba pre " + item + ".");
                SwitchView(View.Fourier);
                VerifyTransform(item.ToString());
            }
            SwitchView(View.Mathematics);
            mathematics.Verify();
            SwitchView(View.Comparison);
            Control conclusion = Controls.Find("comparisonConclusion", true).SingleOrDefault();
            if (conclusion == null)
                throw new InvalidDataException("Pod porovnávacím grafom chýba záver.");
            for (int index = 0; index < sharedQuarters.Items.Count; index++)
            {
                sharedQuarters.SelectedIndex = index;
                comparisonMode.SelectedIndex = 0;
                ComparisonRecord selected = SelectedComparison();
                string key = "s" + selected.sector;
                AveragedWindow spectra = comparison.averaged.rectangular;
                if (chart.Image == null || chart.Image.Width <= 0 ||
                    SelectedComparisonImage() != spectra.images[key] ||
                    !status.Text.Contains("S" + selected.sector + ": " + spectra.datasets[key].m) ||
                    conclusion.Text != DescribeAveragedComparison(spectra.contrasts[key]))
                    throw new InvalidDataException("Spriemerované spektrum sa nezobrazuje pre " + selected + ".");
                comparisonMode.SelectedIndex = 1;
                foreach (bool matched in new[] { false, true })
                {
                    lightCurves.Checked = false;
                    logPower.Checked = false;
                    matchedTime.Checked = matched;
                    ComparisonRecord pair = SelectedComparison();
                    if (chart.Image == null || chart.Image.Width <= 0 || !status.Text.Contains("S" + pair.sector) ||
                        !caption.Text.Contains("Kepler T") || !caption.Text.Contains("TESS T"))
                        throw new InvalidDataException("Porovnanie sa nezobrazuje pre " + pair + ".");
                    if (!conclusion.Text.Contains("0,59–24,47 d⁻¹") ||
                        !conclusion.Text.Contains("Kadencie") ||
                        !conclusion.Text.Contains(pair.sector == 46 ? "križujú" : "3C 273") ||
                        !conclusion.Text.Contains(matched ? "1,70 dňa" : "rôzne dĺžky"))
                        throw new InvalidDataException("Záver nezodpovedá vybranému spektru pre " + pair + ": " +
                            conclusion.Text);
                    logPower.Checked = true;
                    string fitKey = matched ? "matched" : "full";
                    ComparisonLogFit fit = pair.log_fits[fitKey];
                    if (chart.Image == null || chart.Image.Width <= 0 ||
                        SelectedComparisonImage() != pair.images["log_" + fitKey] ||
                        !conclusion.Text.Contains(FormatSlope(fit.kepler)) ||
                        !conclusion.Text.Contains(FormatSlope(fit.tess)))
                        throw new InvalidDataException("Graf s priamkami sa nezobrazuje pre " + pair + ".");
                }
                lightCurves.Checked = true;
                if (chart.Image == null || logPower.Enabled || !caption.Text.Contains("súvislý úsek") ||
                    conclusion.Text.Length != 0)
                    throw new InvalidDataException("Chýbajú svetelné krivky.");
            }
        }

        private void VerifyFullScreen()
        {
            Message enter = Message.Create(Handle, 0x0100, (IntPtr)Keys.F11, IntPtr.Zero);
            Rectangle previous = Bounds;
            Rectangle monitor = Screen.FromControl(this).Bounds;
            FormBorderStyle border = FormBorderStyle;
            if (!ProcessCmdKey(ref enter, Keys.F11) || Bounds != monitor || FormBorderStyle != FormBorderStyle.None)
                throw new InvalidDataException("F11 neotvoril Studio na celú obrazovku.");

            Message escape = Message.Create(Handle, 0x0100, (IntPtr)Keys.Escape, IntPtr.Zero);
            if (!ProcessCmdKey(ref escape, Keys.Escape) || Bounds != previous || FormBorderStyle != border)
                throw new InvalidDataException("Esc neobnovil pôvodnú veľkosť okna.");
            if (!UseAveraged || SelectedComparisonImage() != comparison.averaged.rectangular.images["s46"])
                throw new InvalidDataException("Po návrate z celej obrazovky sa zmenil režim porovnania.");
        }

        private void VerifyTransform(string expected)
        {
            if (chart.Image == null || chart.Image.Width <= 0 ||
                !status.Text.Contains(expected) || !caption.Text.Contains("SciPy"))
                throw new InvalidDataException("Graf FFT sa nedá zobraziť pre " + expected + ".");
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing && chart.Image != null)
                chart.Image.Dispose();
            base.Dispose(disposing);
        }
    }
}
