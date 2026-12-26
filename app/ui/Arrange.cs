// A page for Cricut, where the person puts the cards: drag, turn, add and take off.
using System; using System.Collections.Generic; using System.Linq; using System.Threading.Tasks; using System.Windows; using System.Windows.Automation; using System.Windows.Controls; using System.Windows.Input; using System.Windows.Media; using System.Windows.Shapes; using static U;

partial class Studio
{
    /// One place for a card, in dots (300 for each inch) from the corner of the part that can be cut
    class OnPage { public int x, y; public bool up; public Border box; public int W => up ? 744 : 1039; public int H => up ? 1039 : 744; }
    const int CardGap = 36, CornerLong = 396, CornerShort = 113;
    /// The places of a layout with a name, in the middle of the page. It is the same as in prints.py
    static List<OnPage> Laid(string how, int n, int wide, int high)
    {
        var all = new List<OnPage>(); void put(int x, int y, bool up = false) { if (all.Count < n) all.Add(new OnPage { x = x, y = y, up = up }); }
        if (how == "up") for (int k = 0; k < 4; k++) put(k % 2 * 774, k / 2 * 1069, true);
        else if (how == "diamond") { put(540, 0); put(0, 780); put(1080, 780); if (n > 4) { put(0, 1560); put(1080, 1560); put(540, 2340); } else put(540, 1560); }
        else if (how == "column" || n < 4) for (int k = 0; k < 4; k++) put(0, k * 780);
        else for (int k = 0; k < 6; k++) put(k % 2 * 1080, k / 2 * 780);
        Centre(all, wide, high); return all;
    }
    static void Centre(List<OnPage> all, int wide, int high)
    {
        if (all.Count == 0) return; int x = (wide - (all.Max(p => p.x + p.W) - all.Min(p => p.x))) / 2 - all.Min(p => p.x), y = (high - (all.Max(p => p.y + p.H) - all.Min(p => p.y))) / 2 - all.Min(p => p.y); foreach (var p in all) { p.x += x; p.y += y; }
    }
    static bool Cuttable(OnPage p, int wide, int high)
    {
        int x = Math.Min(p.x, wide - p.x - p.W), y = Math.Min(p.y, high - p.y - p.H); return x >= 0 && y >= 0 && !(x < CornerLong && y < CornerShort) && !(x < CornerShort && y < CornerLong);
    }
    static bool Apart(OnPage a, OnPage b) => Math.Max(Math.Max(b.x - a.x - a.W, a.x - b.x - b.W), Math.Max(b.y - a.y - a.H, a.y - b.y - b.H)) >= 24;
    /// Returns true when the arrangement was saved
    async Task<bool> ArrangeCards()
    {
        string kind = pKind; var set = prints[kind]; bool letter = set.paper == "Letter", good = false; int wide = letter ? 2232 : 2160, high = letter ? 2982 : 3185, pw = letter ? 2550 : 2480, ph = letter ? 3300 : 3508; double k = 560.0 / ph; int most = letter || set.lie == "up" ? 4 : 6;
        List<OnPage> all = null; OnPage on = null; var page = new Canvas { Width = pw * k, Height = ph * k, Background = Brushes.White, ClipToBounds = true, Focusable = true, FocusVisualStyle = null }; AutomationProperties.SetName(page, "Page"); var ground = new Canvas { Width = wide * k, Height = high * k }; Canvas.SetLeft(ground, (pw - wide) / 2 * k); Canvas.SetTop(ground, (ph - high) / 2 * k); page.Children.Add(ground);
        int l = CornerLong, s = CornerShort; var edge = new[] { (l, 0), (wide - l, 0), (wide - l, s), (wide - s, s), (wide - s, l), (wide, l), (wide, high - l), (wide - s, high - l), (wide - s, high - s), (wide - l, high - s), (wide - l, high), (l, high), (l, high - s), (s, high - s), (s, high - l), (0, high - l), (0, l), (s, l), (s, s), (l, s) };
        page.Background = new SolidColorBrush(Color.FromRgb(205, 208, 216)); ground.Children.Add(new Polygon { Points = new PointCollection(edge.Select(p => new Point(p.Item1 * k, p.Item2 * k))), Fill = Brushes.White, Stroke = new SolidColorBrush(Color.FromRgb(140, 145, 160)), StrokeThickness = 1, SnapsToDevicePixels = true });
        var said = T("", "soft"); Button use = null, turn = null, off = null; var bad = (Brush)new SolidColorBrush(Color.FromRgb(214, 48, 62)); var lemon = Brush("lemon"); var line = (Brush)new SolidColorBrush(Color.FromRgb(120, 124, 140));
        Border face(int i)
        {
            var c = set.cards.FirstOrDefault(x => x.i == i); var b = new Border { CornerRadius = new CornerRadius(4), Background = Brushes.WhiteSmoke, Cursor = Cursors.SizeAll, ToolTip = "Drag to move. Double-click to turn", Child = c == null ? null : Pics.Show(PrintUrl(set, c, 336), 336, double.NaN, c.title) }; if (b.Child is Image m) m.Stretch = Stretch.Fill;
            AutomationProperties.SetName(b, "Card " + (i + 1)); return b;
        }
        void show()
        {
            bool fits = all.Count > 0; string why = "";
            foreach (var p in all)
            {
                bool inside = Cuttable(p, wide, high), free = all.All(q => q == p || Apart(p, q)); if (!inside) why = "A card is outside the white part, where the machine cannot cut."; else if (!free && why == "") why = "Two cards are too close. Leave at least 2 mm between them."; if (!inside || !free) fits = false;
                p.box.Width = p.W * k; p.box.Height = p.H * k; Canvas.SetLeft(p.box, p.x * k); Canvas.SetTop(p.box, p.y * k); p.box.BorderBrush = !inside || !free ? bad : p == on ? lemon : line; p.box.BorderThickness = new Thickness(p == on || !inside || !free ? 3 : 1); System.Windows.Controls.Panel.SetZIndex(p.box, p == on ? 2 : 1);
                if (p.box.Child is Image m) m.LayoutTransform = p.up ? Transform.Identity : new RotateTransform(-90);
            }
            said.Text = why != "" ? why : all.Count == 0 ? "Add a card first." : $"{Many(all.Count, "card")} on a page."; said.Foreground = why != "" ? Brush("bad") : Brush("soft"); if (use != null) { use.IsEnabled = fits; turn.IsEnabled = off.IsEnabled = on != null; }
        }
        /// The nearest line to put a card on: the edges and the middle of the page, and the cards around it
        int Near(int v, int size, int full, IEnumerable<(int at, int size)> others)
        {
            var lines = new List<int> { 0, full - size, (full - size) / 2 }; foreach (var o in others) lines.AddRange(new[] { o.at, o.at + o.size - size, o.at + (o.size - size) / 2, o.at + o.size + CardGap, o.at - CardGap - size }); int best = lines.OrderBy(x => Math.Abs(x - v)).First(); return Math.Abs(best - v) <= 40 ? best : v;
        }
        void move(OnPage p, double x, double y, bool near)
        {
            p.x = Math.Max(0, Math.Min(wide - p.W, (int)Math.Round(x))); p.y = Math.Max(0, Math.Min(high - p.H, (int)Math.Round(y))); if (near) { var rest = all.Where(q => q != p).ToList(); p.x = Near(p.x, p.W, wide, rest.Select(q => (q.x, q.W))); p.y = Near(p.y, p.H, high, rest.Select(q => (q.y, q.H))); }
        }
        void flip(OnPage p) { int x = p.x + p.W / 2, y = p.y + p.H / 2; p.up = !p.up; move(p, x - p.W / 2, y - p.H / 2, true); show(); }
        void put(OnPage p)
        {
            p.box = face(all.IndexOf(p)); ground.Children.Add(p.box); Vector grab = default; bool held = false;
            p.box.MouseLeftButtonDown += (o, e) => { e.Handled = true; on = p; page.Focus(); if (e.ClickCount == 2) { flip(p); return; } grab = e.GetPosition(ground) - new Point(p.x * k, p.y * k); held = true; p.box.CaptureMouse(); show(); };
            p.box.MouseMove += (o, e) => { if (!held) return; var at = e.GetPosition(ground) - grab; move(p, at.X / k, at.Y / k, true); show(); }; p.box.MouseLeftButtonUp += (o, e) => { held = false; p.box.ReleaseMouseCapture(); }; p.box.LostMouseCapture += (o, e) => held = false;
        }
        void begin(List<OnPage> places) { if (all != null) foreach (var p in all) ground.Children.Remove(p.box); all = places; on = null; foreach (var p in all) put(p); show(); }
        void add()
        {
            foreach (bool up in new[] { false, true })
                for (int y = 0; y < high; y += 12) for (int x = 0; x < wide; x += 12) { var p = new OnPage { x = x, y = y, up = up }; if (!Cuttable(p, wide, high) || !all.All(q => Apart(p, q))) continue; all.Add(p); put(p); on = p; show(); return; }
            said.Text = "There is no free place for another card. Move some closer together first."; said.Foreground = Brush("bad");
        }
        void drop() { if (on == null) return; ground.Children.Remove(on.box); var left = all.Where(p => p != on).ToList(); begin(left); }
        List<OnPage> kept() { var got = set.own.Select(o => new OnPage { x = o[0], y = o[1], up = o[2] != 0 }).ToList(); if (!got.All(p => Cuttable(p, wide, high))) Centre(got, wide, high); return got; }
        begin(set.lie == "own" && set.own?.Count > 0 ? kept() : Laid(set.lie, Math.Min(most, set.per > 0 ? set.per : most), wide, high));
        new Dialog("Arrange the cards on a page", d =>
        {
            use = B("Use this", async () => { await ChangePages(new { lie = "own", own = all.Select(p => new[] { p.x, p.y, p.up ? 1 : 0 }).ToArray() }); good = true; d.Close(); }, "main", "Every page for Cricut gets the cards in these places"); turn = B(T("Turn"), () => { if (on != null) flip(on); }, "", "On its side or upright. You can also double-click a card"); off = B(T("Take off"), drop, "", "Takes this card off the page (Delete)");
            d.PreviewKeyDown += (o, e) =>
            {
                if (on == null || !page.IsKeyboardFocused) return; int step = Keyboard.Modifiers == ModifierKeys.Shift ? 118 : 12, x = e.Key == Key.Left ? -1 : e.Key == Key.Right ? 1 : 0, y = e.Key == Key.Up ? -1 : e.Key == Key.Down ? 1 : 0; if (e.Key == Key.Delete) { e.Handled = true; drop(); } else if (x != 0 || y != 0) { e.Handled = true; move(on, on.x + x * step, on.y + y * step, false); show(); }
            };
            FrameworkElement ready(string text, string how, string tip) => B(T(text), () => begin(Laid(how, letter ? how == "column" ? 3 : 4 : how == "up" || how == "column" ? 4 : 6, wide, high)), "", tip); show();
            var tools = Col(12, T("Drag the cards to where you want them. They snap to each other and to the middle. The white part is what Design Space can cut."), Bar(B(T("Add a card"), add, "", "Puts another card on a free place"), turn, off, B(T("To the middle"), () => { Centre(all, wide, high); show(); }, "", "Moves everything together to the middle of the page")), H3("Start from"), Bar(ready("On their side", "side", "Two beside each other"), ready("Stacked", "column", "On their side, one above the other"), ready("Upright", "up", "Four upright cards"), ready("Diamond", "diamond", "One, pairs in the middle, and one again")), said,
                Soft("The cards are always 63 x 88 mm. Every page gets the next cards of the set, in these places. Arrow keys move a card by 1 mm, with Shift by 1 cm."), Bar(use, B("Cancel", () => d.Close()))); tools.Width = 300; tools.Margin = new Thickness(20, 0, 0, 0); tools.VerticalAlignment = VerticalAlignment.Top;
            var both = new DockPanel(); DockPanel.SetDock(page, Dock.Left); page.VerticalAlignment = VerticalAlignment.Top; both.Children.Add(page); both.Children.Add(tools); return both;
        }, pw * k + 375).ShowDialog();
        await Task.CompletedTask; return good;
    }
}
