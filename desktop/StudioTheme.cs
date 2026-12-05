using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace QuasarPulse
{
    internal static class StudioTheme
    {
        internal static readonly Color Canvas = Color.FromArgb(11, 17, 28);
        internal static readonly Color Surface = Color.FromArgb(18, 29, 46);
        internal static readonly Color Raised = Color.FromArgb(24, 39, 59);
        internal static readonly Color Hover = Color.FromArgb(31, 51, 74);
        internal static readonly Color Stroke = Color.FromArgb(43, 61, 85);
        internal static readonly Color Ink = Color.FromArgb(239, 247, 255);
        internal static readonly Color Muted = Color.FromArgb(160, 181, 207);
        internal static readonly Color Accent = Color.FromArgb(117, 228, 230);
        internal static readonly Color Violet = Color.FromArgb(189, 173, 255);
        private static readonly float SystemScale = ReadSystemScale();

        private static float ReadSystemScale()
        {
            using (var graphics = Graphics.FromHwnd(IntPtr.Zero))
                return graphics.DpiY / 96f;
        }

        internal static int ScalePixels(int logical)
        {
            return (int)Math.Round(logical * SystemScale);
        }

        internal static void StyleSelector(ComboBox selector)
        {
            selector.FlatStyle = FlatStyle.Flat;
            selector.DrawMode = DrawMode.OwnerDrawFixed;
            selector.ItemHeight = 24;
            selector.HandleCreated += delegate { selector.ItemHeight = ScalePixels(24); };
            selector.BackColor = Raised;
            selector.ForeColor = Ink;
            selector.DrawItem += delegate(object sender, DrawItemEventArgs e) {
                bool edit = (e.State & DrawItemState.ComboBoxEdit) != 0;
                bool selected = !edit && (e.State & DrawItemState.Selected) != 0;
                using (var fill = new SolidBrush(selected ? Hover : Raised))
                    e.Graphics.FillRectangle(fill, e.Bounds);
                if (e.Index >= 0)
                {
                    var bounds = Rectangle.Inflate(e.Bounds, -9, 0);
                    TextRenderer.DrawText(e.Graphics, selector.GetItemText(selector.Items[e.Index]),
                        selector.Font, bounds, Ink, TextFormatFlags.VerticalCenter |
                        TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
                }
                if (!edit)
                    e.DrawFocusRectangle();
            };
        }

        internal static void StyleToggle(CheckBox toggle)
        {
            toggle.Appearance = Appearance.Button;
            toggle.FlatStyle = FlatStyle.Flat;
            toggle.UseVisualStyleBackColor = false;
            toggle.AutoSize = false;
            int textWidth = (int)Math.Ceiling(TextRenderer.MeasureText(toggle.Text, toggle.Font).Width / SystemScale);
            toggle.Size = new Size(textWidth + 26, 30);
            toggle.Margin = new Padding(7, 2, 0, 2);
            toggle.TextAlign = ContentAlignment.MiddleCenter;
            toggle.FlatAppearance.BorderColor = Stroke;
            toggle.FlatAppearance.MouseOverBackColor = Hover;
            toggle.FlatAppearance.CheckedBackColor = Hover;
            toggle.CheckedChanged += delegate { SetToggleColors(toggle); };
            SetToggleColors(toggle);
        }

        private static void SetToggleColors(CheckBox toggle)
        {
            toggle.BackColor = toggle.Checked ? Hover : Surface;
            toggle.ForeColor = toggle.Checked ? Accent : Muted;
            toggle.FlatAppearance.BorderColor = toggle.Checked ? Accent : Stroke;
        }

        internal static void EmphasizeHeadings(RichTextBox richText, string[] headings)
        {
            using (var bold = new Font(richText.Font, FontStyle.Bold))
                foreach (string heading in headings)
                {
                    int start = richText.Text.IndexOf(heading, StringComparison.Ordinal);
                    if (start < 0)
                        continue;
                    richText.Select(start, heading.Length);
                    richText.SelectionFont = bold;
                    richText.SelectionColor = Accent;
                }
            richText.Select(0, 0);
            richText.ScrollToCaret();
        }
    }

    internal sealed class StudioButton : Button
    {
        private bool hovered;
        private bool pressed;
        private bool active;

        internal bool Active
        {
            get { return active; }
            set { active = value; Invalidate(); }
        }

        internal StudioButton(string label, int width)
        {
            Text = label;
            Width = width;
            Height = 34;
            Margin = new Padding(3, 0, 3, 0);
            FlatStyle = FlatStyle.Flat;
            FlatAppearance.BorderSize = 0;
            UseVisualStyleBackColor = false;
            SetStyle(ControlStyles.UserPaint | ControlStyles.ResizeRedraw |
                     ControlStyles.OptimizedDoubleBuffer, true);
            Cursor = Cursors.Hand;
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics graphics = e.Graphics;
            graphics.Clear(Parent == null ? StudioTheme.Surface : Parent.BackColor);
            if (Width < 3 || Height < 3)
                return;
            graphics.SmoothingMode = SmoothingMode.AntiAlias;
            Color fill = active ? StudioTheme.Hover :
                hovered ? StudioTheme.Raised : StudioTheme.Surface;
            if (pressed)
                fill = ControlPaint.Dark(fill, 0.06f);
            Color line = active ? StudioTheme.Accent : StudioTheme.Stroke;
            using (var shape = Rounded(new Rectangle(1, 1, Width - 3, Height - 3), 7))
            using (var background = new SolidBrush(fill))
            using (var border = new Pen(Focused && ShowFocusCues ? StudioTheme.Violet : line))
            {
                graphics.FillPath(background, shape);
                graphics.DrawPath(border, shape);
            }
            Color text = !Enabled ? StudioTheme.Muted : active ? StudioTheme.Accent : StudioTheme.Ink;
            TextRenderer.DrawText(graphics, Text, Font, Rectangle.Inflate(ClientRectangle, -8, 0),
                text, TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter |
                TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
        }

        private static GraphicsPath Rounded(Rectangle bounds, int radius)
        {
            var path = new GraphicsPath();
            int size = Math.Min(radius * 2, Math.Min(bounds.Width, bounds.Height));
            path.AddArc(bounds.Left, bounds.Top, size, size, 180, 90);
            path.AddArc(bounds.Right - size, bounds.Top, size, size, 270, 90);
            path.AddArc(bounds.Right - size, bounds.Bottom - size, size, size, 0, 90);
            path.AddArc(bounds.Left, bounds.Bottom - size, size, size, 90, 90);
            path.CloseFigure();
            return path;
        }

        protected override void OnMouseEnter(EventArgs e) { hovered = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { hovered = false; pressed = false; Invalidate(); base.OnMouseLeave(e); }
        protected override void OnMouseDown(MouseEventArgs e) { pressed = true; Invalidate(); base.OnMouseDown(e); }
        protected override void OnMouseUp(MouseEventArgs e) { pressed = false; Invalidate(); base.OnMouseUp(e); }
        protected override void OnGotFocus(EventArgs e) { Invalidate(); base.OnGotFocus(e); }
        protected override void OnLostFocus(EventArgs e) { Invalidate(); base.OnLostFocus(e); }
    }

    internal sealed class SharpPicture : PictureBox
    {
        internal SharpPicture()
        {
            SetStyle(ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            if (Image == null || ClientSize.Width < 2 || ClientSize.Height < 2)
                return;
            float scale = Math.Min((float)ClientSize.Width / Image.Width, (float)ClientSize.Height / Image.Height);
            int width = Math.Max(1, (int)Math.Round(Image.Width * scale));
            int height = Math.Max(1, (int)Math.Round(Image.Height * scale));
            var destination = new Rectangle((ClientSize.Width - width) / 2, (ClientSize.Height - height) / 2, width, height);
            if (destination.Size == Image.Size)
            {
                e.Graphics.DrawImageUnscaled(Image, destination.Location);
                return;
            }
            GraphicsState state = e.Graphics.Save();
            try
            {
                e.Graphics.InterpolationMode = InterpolationMode.HighQualityBicubic;
                e.Graphics.PixelOffsetMode = PixelOffsetMode.HighQuality;
                using (var edges = new System.Drawing.Imaging.ImageAttributes())
                {
                    edges.SetWrapMode(WrapMode.TileFlipXY);
                    e.Graphics.DrawImage(Image, destination, 0, 0, Image.Width, Image.Height, GraphicsUnit.Pixel, edges);
                }
            }
            finally
            {
                e.Graphics.Restore(state);
            }
        }
    }

    internal sealed class OrbitMark : Control
    {
        internal OrbitMark()
        {
            TabStop = false;
            SetStyle(ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            Graphics graphics = e.Graphics;
            graphics.SmoothingMode = SmoothingMode.AntiAlias;
            graphics.TranslateTransform(Width * 0.48f, Height * 0.50f);
            float scale = Math.Min(Width, Height) / 42f;
            graphics.ScaleTransform(scale, scale);
            using (var halo = new SolidBrush(StudioTheme.Raised))
            using (var aqua = new Pen(StudioTheme.Accent, 1.5f))
            using (var violet = new Pen(StudioTheme.Violet, 1.25f))
            using (var core = new SolidBrush(StudioTheme.Ink))
            {
                graphics.FillEllipse(halo, -18, -18, 36, 36);
                GraphicsState state = graphics.Save();
                graphics.RotateTransform(-35);
                graphics.DrawEllipse(aqua, -16, -7, 32, 14);
                graphics.RotateTransform(70);
                graphics.DrawEllipse(violet, -16, -7, 32, 14);
                graphics.Restore(state);
                graphics.FillEllipse(core, -3, -3, 6, 6);
            }
        }
    }
}
