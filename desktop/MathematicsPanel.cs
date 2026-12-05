using System;
using System.Drawing;
using System.IO;
using System.Windows.Forms;

namespace QuasarPulse
{
    internal sealed class Mathematics
    {
        public MathTopic[] topics { get; set; }
    }

    internal sealed class MathTopic
    {
        public string title { get; set; }
        public string text { get; set; }
        public string image { get; set; }

        public override string ToString()
        {
            return title;
        }
    }

    internal sealed class MathematicsPanel : UserControl
    {
        private readonly ListBox topics = new ListBox {
            Dock = DockStyle.Fill, DrawMode = DrawMode.OwnerDrawFixed,
            SelectionMode = SelectionMode.One, IntegralHeight = false, BorderStyle = BorderStyle.None,
            BackColor = StudioTheme.Surface, ForeColor = StudioTheme.Ink,
            AccessibleName = "Témy Fourierovej analýzy"
        };
        private readonly Label heading = new Label { Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft,
            ForeColor = StudioTheme.Ink, AutoEllipsis = true };
        private readonly PictureBox formula = new SharpPicture {
            Dock = DockStyle.Fill, SizeMode = PictureBoxSizeMode.Zoom,
            BackColor = MainWindow.Background
        };
        private readonly RichTextBox explanation = new RichTextBox {
            Dock = DockStyle.Fill, ReadOnly = true, ScrollBars = RichTextBoxScrollBars.Vertical,
            BackColor = MainWindow.Surface, ForeColor = MainWindow.Ink,
            BorderStyle = BorderStyle.None, AccessibleName = "Vysvetlenie matematiky"
        };
        private readonly RowStyle formulaHeight = new RowStyle(SizeType.Absolute, 127);

        internal MathematicsPanel(Mathematics math)
        {
            BackColor = StudioTheme.Surface;
            var split = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 2,
                RowCount = 1, Padding = new Padding(12) };
            split.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 231));
            split.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            split.RowStyles.Add(new RowStyle(SizeType.Percent, 100f));
            topics.Margin = new Padding(0, 0, 10, 0);
            topics.ItemHeight = 51;
            topics.HandleCreated += delegate { topics.ItemHeight = StudioTheme.ScalePixels(51); };
            topics.DrawItem += DrawTopic;
            split.Controls.Add(topics, 0, 0);

            var article = new TableLayoutPanel {
                Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 3,
                Padding = new Padding(15, 0, 3, 5), Margin = new Padding(4, 0, 0, 0)
            };
            article.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            article.RowStyles.Add(new RowStyle(SizeType.Absolute, 43));
            article.RowStyles.Add(formulaHeight);
            article.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            heading.Font = new Font("Segoe UI", 15, FontStyle.Bold);
            explanation.Font = new Font("Segoe UI", 11.5f);
            explanation.Margin = new Padding(0, 9, 0, 0);
            article.Controls.Add(heading, 0, 0);
            article.Controls.Add(formula, 0, 1);
            article.Controls.Add(explanation, 0, 2);
            split.Controls.Add(article, 1, 0);
            Controls.Add(split);
            topics.Items.AddRange(math.topics);
            topics.SelectedIndexChanged += delegate { LoadTopic(); };
            topics.SelectedIndex = 0;
        }

        private void DrawTopic(object sender, DrawItemEventArgs e)
        {
            if (e.Index < 0)
                return;
            bool selected = (e.State & DrawItemState.Selected) != 0;
            var bounds = Rectangle.Inflate(e.Bounds, -2, -2);
            using (var fill = new SolidBrush(selected ? StudioTheme.Hover : StudioTheme.Raised))
                e.Graphics.FillRectangle(fill, bounds);
            if (selected)
                using (var accent = new SolidBrush(StudioTheme.Accent))
                    e.Graphics.FillRectangle(accent, bounds.Left, bounds.Top, 3, bounds.Height);
            TextRenderer.DrawText(e.Graphics, topics.GetItemText(topics.Items[e.Index]), e.Font,
                Rectangle.Inflate(bounds, -10, -5), selected ? StudioTheme.Accent : StudioTheme.Ink,
                TextFormatFlags.WordBreak | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix);
            e.DrawFocusRectangle();
        }

        private void LoadTopic()
        {
            var topic = (MathTopic)topics.SelectedItem;
            Image previous = formula.Image;
            using (Stream stream = Program.OpenResource("M_" + topic.image))
            using (Image image = Image.FromStream(stream))
                formula.Image = new Bitmap(image);
            if (previous != null)
                previous.Dispose();
            heading.Text = topic.title;
            formula.AccessibleName = "Vzorec témy " + topic.title;
            explanation.Text = topic.text.Replace("\n", Environment.NewLine);
            explanation.SelectAll();
            explanation.SelectionFont = explanation.Font;
            explanation.SelectionColor = explanation.ForeColor;
            StudioTheme.EmphasizeHeadings(explanation, new[] { "Symboly a jednotky.", "Intuícia.", "Príklad.", "Kód." });
        }

        internal void Verify()
        {
            for (int index = 0; index < topics.Items.Count; index++)
            {
                topics.SelectedIndex = index;
                if (formula.Image == null || formula.Image.Width <= 0 ||
                    !explanation.Text.Contains("Symboly a jednotky.") || !explanation.Text.Contains("Kód."))
                    throw new InvalidDataException("Matematická téma sa nenačítala.");
            }
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing && formula.Image != null)
                formula.Image.Dispose();
            base.Dispose(disposing);
        }
    }
}
