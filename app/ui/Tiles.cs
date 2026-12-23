using System; using System.Collections.Generic; using System.Globalization; using System.Linq; using System.Threading.Tasks; using System.Windows; using System.Windows.Automation; using System.Windows.Controls; using System.Windows.Input; using System.Windows.Media;
using static U;

/// Every tile has the same parts in the same places: title, line, picture, three lines of text, one wide button, a row of icons.
/// What a tile says may change, its size may not.
partial class Studio
{
    const double TileWide = 264, TilePic = 284, WallWide = 344, WallPic = 204;
    /// One line. What does not fit ends in dots, and the tip has all of it
    public static TextBlock One(string text, string colour = "text", double size = 14, bool bold = false) { var t = T(text, colour, size, bold); t.TextWrapping = TextWrapping.NoWrap; t.TextTrimming = TextTrimming.CharacterEllipsis; t.ToolTip = text; return t; }
    /// Always as high as this many lines
    public static Border Lines(int n, string text, string colour = "soft") { var t = T(text, colour, 13); t.LineHeight = 18; t.LineStackingStrategy = LineStackingStrategy.BlockLineHeight; t.TextTrimming = TextTrimming.CharacterEllipsis; t.VerticalAlignment = VerticalAlignment.Top; t.ToolTip = string.IsNullOrWhiteSpace(text) ? null : text; return new Border { Height = 18 * n, Child = t }; }
    /// Six places for icons. An empty place stays empty, so every action keeps its own spot
    static Grid Icons(params Button[] all)
    {
        var g = new Grid { Height = 33 }; for (int i = 0; i < 6; i++) g.ColumnDefinitions.Add(new ColumnDefinition());
        for (int i = 0; i < all.Length; i++) if (all[i] is Button b) { b.Width = 36; b.HorizontalAlignment = i == 5 ? HorizontalAlignment.Right : HorizontalAlignment.Left; Grid.SetColumn(b, i); g.Children.Add(b); }
        return g;
    }
    /// The inside of a tile. corner: a small picture on top of the large one, such as the face that is followed
    static StackPanel Inside(FrameworkElement pic, double high, FrameworkElement say, Button main, Grid icons, FrameworkElement corner = null)
    {
        var place = new Grid { Height = high, ClipToBounds = true, Children = { pic } }; if (corner != null) { corner.HorizontalAlignment = HorizontalAlignment.Right; corner.VerticalAlignment = VerticalAlignment.Bottom; corner.Margin = new Thickness(0, 0, 6, 6); place.Children.Add(corner); }
        var wide = new Border { Height = 35, Child = main }; if (icons == null) return Col(8, place, say, Stretched(wide, main)); if (main != null) main.HorizontalAlignment = HorizontalAlignment.Stretch; return Col(8, place, say, wide, icons);
    }
    static Border Stretched(Border at, Button b) { if (b != null) b.HorizontalAlignment = HorizontalAlignment.Stretch; return at; }
    static Border Tile(string id, FrameworkElement title, string line, StackPanel inside, double wide = TileWide, string edge = "line", string back = "panel") => new Border { Tag = id, Uid = id.Replace("True", "").Replace("False", ""), Width = wide, Margin = new Thickness(0, 0, 12, 12), VerticalAlignment = VerticalAlignment.Top, Background = Brush(back), BorderBrush = Brush(edge), BorderThickness = new Thickness(1), CornerRadius = new CornerRadius(10), Padding = new Thickness(10),
        Child = Col(4, new Border { Height = 20, Child = title }, new Border { Height = 18, Child = One(line, "soft", 13) }, inside) };
    static FrameworkElement Mat(UIElement inside) => new Border { Background = Brush("mat"), CornerRadius = new CornerRadius(7), Margin = new Thickness(2), Padding = new Thickness(5), Child = inside };
    /// One that went wrong: the reason stands where the picture would be
    static StackPanel Failed(Job j, double high, Button again, Button away) => Inside(new Border { Background = Brush("raise"), CornerRadius = new CornerRadius(8), Child = new ScrollViewer { VerticalScrollBarVisibility = ScrollBarVisibility.Auto, Focusable = false, Padding = new Thickness(12), Content = T(j.error ?? "", "bad") } }, high, Lines(3, "This one did not work."), again, Icons(null, null, null, null, null, away));
    static FrameworkElement Warned(Job j, string text) => !string.IsNullOrEmpty(j.error) ? Lines(3, j.error, "bad") : !string.IsNullOrEmpty(j.warn) ? Lines(3, j.warn, "lemon") : Lines(3, text);
    Button SmallPic(string url, string name, string tip) { var b = Look(url, name, 52); b.Padding = new Thickness(2); b.Width = 58; b.ToolTip = tip; b.BorderBrush = Brush("line"); return b; }

    /// Four drafts of a new character, side by side: one of them becomes the character. When one is chosen the others wait, small, until it is saved
    Border FourTile(List<Job> all)
    {
        var open = all.Where(x => x.Offered).ToList(); var first = open[0]; string who = first.title, id = first.four; bool chosen = all.Count > open.Count, live = open.Any(x => x.Live); var row = new WrapPanel();
        async Task choose(Job j) { await Api.Do($"/api/jobs/{j.id}/choose", new { }); await Refresh(); Toast($"This is {who} now. The app finishes the picture, then you save it."); }
        async Task drop() { if (!Dialog.Sure($"Discard {(open.Count == 1 ? "this draft" : $"these {open.Count} drafts")} of {who}? This can't be undone.", "Discard")) return; foreach (var x in open) await Act(x.id, "discard"); await Refresh(); }
        int n = 0;
        foreach (var j in open)
        {
            string nth = $"{who}, draft {++n}"; FrameworkElement one;
            if (chosen) one = Col(6, Look(Draft(j), nth, 120), B(T("Choose"), () => choose(j), "", "Changed your mind? This one is finished too, and the one you save is the character"));
            else if (j.Live) one = Progress(j);
            else if (j.status == "failed") one = Failed(j, TilePic, B("Try again", async () => { await Redraw(j); await Refresh(); }), null);
            else { var pick = B(T("Choose this one", "dark", 14, true), () => choose(j), "main", $"This one becomes {who}. The app finishes it, and the others wait until you save it"); AutomationProperties.SetName(pick, $"Choose draft {n}"); one = Inside(Look(Draft(j), nth), TilePic, Lines(1, j.warn ?? "", "lemon"), pick, null); }
            row.Children.Add(new Border { Width = chosen ? 104 : 236, Margin = new Thickness(0, 0, 10, 0), Child = one });
        }
        var say = One(chosen ? "Set aside. They go when you save the one you chose." : live ? "Four different ones are coming. You can choose as soon as you like one." : "Which one is it? Click a picture to see it large.", "soft", 13);
        var others = chosen ? null : B(T("Draw four others"), async () => { await Api.Do($"/api/four/{id}/again", new { }); await Refresh(); }, "", "None of them is right: draws them again with other faces, outfits and poses. What you chose yourself stays", !live && Ready);
        var body = Col(8, say, row, Bar(others, B("Discard", drop, "", "Throws these drafts away")));
        return Tile("four" + id + chosen + live, One(chosen ? $"The other drafts of {who}" : $"Choose {who}", "text", 14, true), TileLine(first), body, double.NaN, chosen ? "line" : "lemon");
    }

    /// Other tags or words for something that is drawn again, in a window of its own
    void ChangeTags(Job j)
    {
        bool text = j.kind == "wear" || j.whole; object inside = text ? Field(j.whole ? "The background in words" : "The outfit in words", TagArea(redo.TryGetValue(j.id, out var t) ? t : j.prompt, 5, v => redo[j.id] = v)) : (object)DraftPieces(j);
        new Dialog("Change " + j.title, d => Col(14, inside, Bar(B("Regenerate", async () => { await Redraw(j); d.Close(); await Poll(); Render(); }, "main", "Draws it again with these tags"), B("Reset", () => { redo.Remove(j.id); fulls.Remove(j.id); d.Close(); }, "", "Puts the tags back as they were"), B(T("Done"), () => d.Close(), "", "Keeps the changes for the next time you press Regenerate"))), 620).ShowDialog();
    }
    /// A box for tags, always three lines high. More than that scrolls inside it
    static ScrollViewer TagLines(UIElement tags)
    {
        var s = new ScrollViewer { VerticalScrollBarVisibility = ScrollBarVisibility.Visible, Focusable = false, Content = tags };
        s.PreviewMouseWheel += (o, e) => { if (e.Delta > 0 ? s.VerticalOffset > 0 : s.VerticalOffset < s.ScrollableHeight) return; e.Handled = true; (VisualTreeHelper.GetParent(s) as UIElement)?.RaiseEvent(new MouseWheelEventArgs(e.MouseDevice, e.Timestamp, e.Delta) { RoutedEvent = UIElement.MouseWheelEvent }); };  // at the end, the wheel moves the page
        return s;
    }
    /// The words of a background or an outfit are what the person typed. Those of a character are only shown where the app is made
    Button TagsButton(Job j) => !Develop && j.kind != "wear" && !j.whole ? null : B("Change tags", () => ChangeTags(j), "", j.kind == "wear" || j.whole ? "Change the words, and draw it again" : "Change the look, pose or actions, and draw it again");
}
