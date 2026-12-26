// A page with new pictures: what is being drawn stands still at the top, the tiles under it keep their places.
using System; using System.Collections.Generic; using System.Linq; using System.Threading.Tasks; using System.Windows; using System.Windows.Automation; using System.Windows.Controls; using System.Windows.Media;
using static U;

/// Tiles in rows. Every run of the queue starts a new row, so a picture that is added to one run does not push those of another along
class Rows : WrapPanel
{
    public static readonly DependencyProperty Run = DependencyProperty.RegisterAttached("Run", typeof(int), typeof(Rows), new PropertyMetadata(0));
    Size Go(double wide, bool put)
    {
        double x = 0, y = 0, high = 0, most = 0; int run = 0; bool first = true;
        foreach (UIElement c in InternalChildren)
        {
            if (!put) c.Measure(new Size(double.PositiveInfinity, double.PositiveInfinity)); var s = c.DesiredSize; int own = (int)c.GetValue(Run);
            if (!first && (own != run || x + s.Width > wide)) { y += high; x = high = 0; } first = false; run = own; if (put) c.Arrange(new Rect(new Point(x, y), s)); x += s.Width; high = Math.Max(high, s.Height); most = Math.Max(most, x);
        }
        return new Size(most, y + high);
    }
    protected override Size MeasureOverride(Size s) => Go(s.Width, false);
    protected override Size ArrangeOverride(Size s) { Go(s.Width, true); return s; }
}

/// The parts of such a page. They stay, only what is in them changes: a list that is made anew forgets where it was scrolled to
class Desk
{
    public readonly DockPanel All; public readonly Border Head = new Border { Padding = new Thickness(14, 14, 14, 10) }, Room = new Border { Visibility = Visibility.Collapsed, Margin = new Thickness(14, 0, 14, 10), Background = Brush("panel"), BorderBrush = Brush("lemon"), BorderThickness = new Thickness(1), CornerRadius = new CornerRadius(10), Padding = new Thickness(10) };
    public readonly ScrollViewer List = Scroll(null), Queue = new ScrollViewer { VerticalScrollBarVisibility = ScrollBarVisibility.Auto, Focusable = false };
    public readonly ContentControl Now = new ContentControl { Focusable = false }, Above = new ContentControl { Focusable = false }; public Image Pic = new Image(); public string On = "";
    readonly Grid inside; readonly double wide; readonly Dictionary<string, (int run, double n)> places = new Dictionary<string, (int, double)>(); int run; double last; bool busy;
    /// wide: how wide the live picture is, compared with how high
    public Desk(double wide)
    {
        this.wide = wide; var g = inside = new Grid(); g.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto }); g.ColumnDefinitions.Add(new ColumnDefinition()); var line = new DockPanel { Margin = new Thickness(14, 0, 0, 0) }; DockPanel.SetDock(Above, Dock.Top); line.Children.Add(Above); line.Children.Add(Queue); Grid.SetColumn(line, 1); g.Children.Add(Now); g.Children.Add(line); Room.Child = g;
        DockPanel.SetDock(Head, Dock.Top); DockPanel.SetDock(Room, Dock.Top); All = new DockPanel { Children = { Head, Room, List } }; All.SizeChanged += (s, e) => Size(); Size(); AutomationProperties.SetName(Room, "Being drawn"); AutomationProperties.SetName(Queue, "Waiting");
        ((Border)List.Content).Padding = new Thickness(14, 2, 14, 14);
    }
    public double High { get; private set; } public double Wide => High * wide;
    void Size() { High = Math.Round(Math.Max(210, Math.Min(400, All.ActualHeight * .4))); inside.Height = High; /* a long line of waiting pictures scrolls */ if (Now.Content is Grid g) { g.Height = High; if (g.ColumnDefinitions.Count > 1) g.ColumnDefinitions[0].Width = new GridLength(Wide); } }
    public void Fill(UIElement inside) => ((Border)List.Content).Child = inside;
    public void Open(bool on) => Room.Visibility = on ? Visibility.Visible : Visibility.Collapsed;
    /// Every tile and where it is on the screen
    List<(string id, double y)> Seen() => ((((Border)List.Content).Child as Panel)?.Children.OfType<WrapPanel>() ?? new WrapPanel[0]).SelectMany(p => p.Children.OfType<Border>()).Where(t => t.Uid != "" && t.IsVisible).Select(t => (t.Uid, t.TranslatePoint(new Point(), All).Y)).ToList();
    /// Changes the page. When the list was scrolled down, the tiles that the person is looking at stay where they are on the screen
    public void Change(Action how)
    {
        how(); if (was == null || was.Count == 0) return;
        All.UpdateLayout(); var now = Seen().GroupBy(t => t.id).ToDictionary(g => g.Key, g => g.First().y); foreach (var t in was) if (now.TryGetValue(t.id, out double y)) { if (Math.Abs(y - t.y) > .5) { List.ScrollToVerticalOffset(List.VerticalOffset + y - t.y); List.UpdateLayout(); } return; }
    }
    public bool IsOpen => Room.Visibility == Visibility.Visible;
    public bool Has(string id) => places.ContainsKey(id);
    List<(string id, double y)> was;
    /// Called before the tiles are made: they are used again, so after that it is too late to see where they were. Pictures that come after everything was ready go in front of the older ones
    public void Begin(bool live)
    {
        if (live && !busy) run++; busy = live; double top = All.ActualHeight - List.ActualHeight; was = List.VerticalOffset > 0 && List.IsVisible ? Seen().Where(t => t.y > top - 250 && t.y < All.ActualHeight).ToList() : null;
    }
    /// A tile gets its place when it is there for the first time, behind the others of the same run, and never moves. beside: it goes just before that one
    public (int, double) Place(string id, string beside = null)
    {
        if (!places.TryGetValue(id, out var p)) places[id] = p = beside != null && places.TryGetValue(beside, out var b) ? (b.run, b.n - .5) : (run, ++last); return (-p.run, p.n);
    }
    /// Puts a tile in its run
    public T In<T>(string id, T tile) where T : UIElement { tile.SetValue(Rows.Run, places.TryGetValue(id, out var p) ? p.run : 0); return tile; }
}

partial class Studio
{
    readonly Dictionary<string, Desk> desks = new Dictionary<string, Desk>();
    Desk DeskOf(string key, double wide = .78) { if (!desks.TryGetValue(key, out var d)) desks[key] = d = new Desk(wide); return d; }
    /// Puts a page together. page: its jobs; old: is there a tile for this one? list: everything below what is being drawn
    void Lay(Desk d, ContentControl box, UIElement head, List<Job> page, Func<Job, bool> old, UIElement list)
    {
        var live = page.Where(j => j.Live).OrderBy(j => j.place).ToList(); bool open = live.Count > 0 && (d.IsOpen || live.Count > 1 || !old(live[0])); // one that is drawn again shows that on its own tile
        if (box.Content != d.All) box.Content = d.All; d.Change(() =>
        {
            d.Head.Child = head; d.Fill(list);
            if (!open) { d.Open(false); d.On = ""; d.Now.Content = null; d.Queue.Content = null; d.Pic.Source = null; return; }
            var now = live.FirstOrDefault(j => j.status == "working") ?? live.FirstOrDefault(j => d.On.StartsWith(j.id)) ?? live[0];
            if (d.On != now.id + Preview) { d.On = now.id + Preview; d.Now.Content = NowCard(d, now); }
            var (above, rows) = Waiting(live.Where(j => j != now).ToList()); d.Above.Content = above; d.Queue.Content = rows; d.Open(true);
        });
    }
    /// What is being drawn: large, and always in the same place
    Grid NowCard(Desk d, Job job)
    {
        var old = d.Pic; if (old.Parent is Border was) was.Child = null; var before = old.Source; if (before != null) old.Opacity = .3; // the last picture stays, faint, until the first look at this one
        var (say, stop, retry, update) = Work(job, old); stop.HorizontalAlignment = HorizontalAlignment.Stretch;
        var text = Col(8, One(job.title, "text", 16, true), One(job.kind == "wear" ? "Outfit" : TileLine(job), "soft", 13), say, stop, Icons(retry, AskedButton(job))); text.Width = 236; text.Margin = new Thickness(Preview ? 14 : 0, 0, 0, 0);
        var g = new Grid { Height = d.High }; if (Preview) { g.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(d.Wide) }); g.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto }); g.Children.Add(Mat(old)); Grid.SetColumn(text, 1); }
        g.Children.Add(text); Follow(g, async () => { await update(); if (old.Source != before) old.Opacity = 1; }); return g;
    }
    /// The line, the bar and the time of something that is being made, with its buttons. pic shows it while it is drawn
    (Grid say, Button stop, Button retry, Func<Task> update) Work(Job job, Image pic)
    {
        var text = One(Stage(job)); var rest = One(" ", "soft", 13); var (track, fill) = Track(); AutomationProperties.SetName(pic, "Live preview"); var frame = Frames(pic);
        var retry = job.kind == "edit" ? null : B("Retry", async () =>
        {
            if (job.kind == "anim" && !Dialog.Sure($"Start the animation of {job.title} again? What is done so far is lost.", "Start again")) return;
            try { await Api.Do($"/api/jobs/{job.id}/restart"); } finally { await Poll(); }
        }); if (retry != null) retry.IsEnabled = job.retry;
        var stop = B(Glyph.With("Stop"), async () => { if (!Dialog.Sure($"Stop making {job.title}? What is done so far is lost.", "Stop")) return; await Api.Do($"/api/jobs/{job.id}/cancel"); await Poll(); }, "", "Stops making this one"); AutomationProperties.SetName(stop, "Stop");
        return (new Grid { Height = 54, Children = { Col(4, text, track, rest) } }, stop, retry, async () =>
        {
            var j = Jobs.Concat(Fix).FirstOrDefault(x => x.id == job.id); if (j == null || !j.Live) return;
            if (retry != null) retry.IsEnabled = j.retry;
            text.Text = Stage(j); text.ToolTip = text.Text; Glide.Width(fill, track.ActualWidth * Part(j) / 100); rest.Text = (j.redoing > 0 ? $"Movement {j.redoing} again. " : "") + (j.held ? " " : LeftOf(j.left) + (j.status == "waiting" ? " of work" : " left"));
            await frame(j);
        });
    }
}
