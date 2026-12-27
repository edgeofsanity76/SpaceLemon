// Where on the large picture each tag of the prompt has its influence.
using System; using System.Collections.Generic; using System.Linq; using System.Threading.Tasks; using System.Windows; using System.Windows.Automation; using System.Windows.Controls; using System.Windows.Data; using System.Windows.Media; using System.Windows.Media.Imaging;
using static U;

public class HeatTag { public string tag, map; public bool place; }
public class HeatMap { public int w, h; public List<HeatTag> tags; }

partial class Studio
{
    bool askHeat; Image heatPic; // askHeat: the tags beside the picture show where they work, until the picture is closed
    void ClearHeat() { if (heatPic == null) return; wholeBox.Children.Remove(heatPic); heatPic = null; }
    /// From nothing over blue and yellow to red
    static BitmapSource HeatPicture(HeatTag t, int w, int h)
    {
        var m = Convert.FromBase64String(t.map); var px = new byte[w * h * 4]; for (int i = 0; i < w * h && i < m.Length; i++)
        {
            double v = m[i] / 255.0, r = Math.Min(1, v * 2), g = 1 - Math.Abs(v - .5) * 2, b = Math.Max(0, 1 - v * 2), a = Math.Pow(v, .8) * .72;
            px[i * 4] = (byte)(b * a * 255); px[i * 4 + 1] = (byte)(g * a * 255); px[i * 4 + 2] = (byte)(r * a * 255); px[i * 4 + 3] = (byte)(a * 255);
        }
        var pic = BitmapSource.Create(w, h, 96, 96, PixelFormats.Pbgra32, null, px, w * 4); pic.Freeze(); return pic;
    }
    void ShowHeat(HeatTag t, HeatMap all)
    {
        ClearHeat(); if (t == null || string.IsNullOrEmpty(t.map)) return;
        var pic = heatPic = new Image { Source = HeatPicture(t, all.w, all.h), Stretch = Stretch.Fill, IsHitTestVisible = false, HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Center }; AutomationProperties.SetName(pic, "Heatmap of " + t.tag); RenderOptions.SetBitmapScalingMode(pic, BitmapScalingMode.HighQuality);
        pic.SetBinding(WidthProperty, new Binding("ActualWidth") { Source = wholePic }); pic.SetBinding(HeightProperty, new Binding("ActualHeight") { Source = wholePic }); pic.SetBinding(RenderTransformProperty, new Binding("RenderTransform") { Source = wholePic }); wholeBox.Children.Add(pic);
    }
    /// The tags of the prompt, to point at. query: job=... or f=...; there: is this still the picture that is shown?
    async void FillHeat(ContentControl inside, string query, Func<bool> there)
    {
        inside.Content = T("Looking where every tag goes. This takes a few seconds, or until the picture that is being drawn is ready.", "soft", 13); HeatMap all; string[] tags;
        try
        {
            var a = await Api.Get<Asked>("/api/asked?" + query); if (!there()) return; tags = PromptWords(a.prompt).ToArray(); string what = Uri.UnescapeDataString(query.Substring(query.IndexOf('=') + 1).Split('&')[0]);
            all = await Api.Post<HeatMap>("/api/heat", query.StartsWith("job=") ? new { job = what, tags = tags.Select(Bare).ToArray() } : (object)new { f = what, tags = tags.Select(Bare).ToArray() });
        }
        catch (Problem e) { if (there()) inside.Content = T(e.Message, "soft", 13); return; }
        if (!there()) return;
        HeatTag on = null; var chips = new List<(Button b, HeatTag t)>(); var name = T("", "text", 14, true); var about = Soft("");
        void show(HeatTag t)
        {
            ShowHeat(t, all); foreach (var (b, x) in chips) { b.BorderBrush = Brush(x == on ? "lemon" : "line"); b.BorderThickness = new Thickness(x == on ? 2 : 1); b.Padding = new Thickness(x == on ? 8 : 9, x == on ? 3 : 4, x == on ? 8 : 9, x == on ? 4 : 5); }
            name.Text = t == null ? "No tag chosen" : TagText(t.tag); about.Text = t == null ? "Point at a tag, or click one to keep it." : t.map == "" ? "The model does not read this tag as words of its own." : t.place ? "Red is where this tag works most." : "This tag has no clear place: it works on the whole picture.";
        }
        FrameworkElement group(IEnumerable<HeatTag> those)
        {
            var w = new WrapPanel(); foreach (var t in those)
            {
                var b = B(T(TagText(t.tag), "text", 13), () => { on = on == t ? null : t; show(on); whole.Focus(); }, "", null); AutomationProperties.SetName(b, TagText(t.tag)); b.MinHeight = 0; b.Margin = new Thickness(0, 0, 6, 6); ((TextBlock)b.Content).TextWrapping = TextWrapping.Wrap; chips.Add((b, t)); b.MouseEnter += (s, e) => show(t); w.Children.Add(b);
            }
            w.Background = Brushes.Transparent; w.MouseLeave += (s, e) => show(on); return w;
        }
        var placed = all.tags.Where(t => t.place).ToList(); var rest = all.tags.Where(t => !t.place).ToList(); var head = new Border { MinHeight = 62, Child = Col(3, name, about) }; // the tags below stay where they are when the text gets shorter
        inside.Content = Col(12, T("Point at a tag to see where it works on the picture, or click it to keep it there.", "soft", 13), head, placed.Count == 0 ? null : Col(8, H3("Tags with a place"), group(placed)), rest.Count == 0 ? null : Col(8, H3("Tags for the whole picture"), group(rest)), Soft("This is measured on this picture, with the prompt it was drawn with."));
        on = placed.FirstOrDefault(); show(on);
    }
}
