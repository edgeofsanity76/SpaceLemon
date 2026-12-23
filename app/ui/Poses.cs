using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Media.Imaging;
using static U;

public class PoseLook : PoseRead { public string look; public int points; }
public class PosesSaved { public int saved; }

/// The library of saved poses: choose one by eye, and bring in many from pictures at once
partial class Studio
{
    const int PosesAtOnce = 500; static readonly string[] PoseFiles = { ".png", ".jpg", ".jpeg", ".webp", ".bmp" };
    static List<string> PosePictures()
    {
        var o = new Microsoft.Win32.OpenFileDialog { Filter = "Pictures|*.png;*.jpg;*.jpeg;*.webp;*.bmp", Title = "Choose pictures, each with one clear figure", Multiselect = true };
        return o.ShowDialog(Current()) == true ? o.FileNames.ToList() : null;
    }
    static Window Current() => Application.Current.Windows.OfType<Window>().FirstOrDefault(w => w.IsActive) ?? Me;
    static List<string> PoseFolder()
    {
        var f = AskFolder("Choose the folder with pictures. Folders inside it count too."); if (f == null) return null; var got = new List<string>(); var todo = new Stack<string>(); todo.Push(f);
        while (todo.Count > 0 && got.Count < PosesAtOnce * 4)
            try { var d = todo.Pop(); got.AddRange(Directory.GetFiles(d).Where(x => PoseFiles.Contains(Path.GetExtension(x).ToLowerInvariant())).OrderBy(x => x, StringComparer.OrdinalIgnoreCase)); foreach (var x in Directory.GetDirectories(d)) todo.Push(x); }
            catch (Exception e) when (e is UnauthorizedAccessException || e is IOException) { } // a folder that may not be read is left out
        if (got.Count == 0) throw new Problem("There are no pictures in that folder. PNG, JPG, WebP and BMP can be read.");
        return got;
    }
    /// All saved poses as pictures. Gives the one that was clicked
    public async Task<Pose> PoseLibrary()
    {
        var mine = await Api.Get<List<PoseRow>>("/api/poses"); Pose got = null; var gone = new HashSet<string>(); bool picking = false; string find = "";
        new Dialog("My poses", d =>
        {
            var box = new ContentControl { Focusable = false }; var foot = new ContentControl { Focusable = false };
            async Task import(List<string> files) { if (files == null) return; if (await ImportPoses(files) > 0) { mine = await Api.Get<List<PoseRow>>("/api/poses"); draw(); } }
            void feet() => foot.Content = picking ? Bar(B(gone.Count == 0 ? "Remove" : $"Remove {gone.Count}", async () =>
                {
                    if (!Dialog.Sure($"Remove {Many(gone.Count, "saved pose")}? Pictures made with them stay.", "Remove")) return;
                    foreach (var n in gone.ToList()) await Api.Do("/api/poses/remove", new { name = n }); gone.Clear(); picking = false; mine = await Api.Get<List<PoseRow>>("/api/poses"); draw();
                }, "main", "Removes the ticked poses", gone.Count > 0), B("Tick all", () => { foreach (var x in shown()) gone.Add(x.name); draw(); }), B("Cancel", () => { picking = false; gone.Clear(); draw(); }))
                : Bar(B("Close", () => d.Close()), mine.Count == 0 ? null : B("Remove poses", () => { picking = true; draw(); }, "plain", "Tick the poses you don't want any more"));
            List<PoseRow> shown() => mine.Where(x => x.name.IndexOf(find.Trim(), StringComparison.OrdinalIgnoreCase) >= 0).ToList();
            void draw()
            {
                var w = new WrapPanel(); foreach (var x in shown())
                {
                    var name = T(x.name, "soft", 12); name.TextTrimming = TextTrimming.CharacterEllipsis; name.TextWrapping = TextWrapping.NoWrap; name.HorizontalAlignment = HorizontalAlignment.Center;
                    var pic = new Border { Child = new PoseBoard(x.pose, 150, true) { HorizontalAlignment = HorizontalAlignment.Center }, Height = 150 }; FrameworkElement tile;
                    if (picking) tile = Tick(Col(4, pic, name), gone.Contains(x.name), v => { if (v) gone.Add(x.name); else gone.Remove(x.name); feet(); });
                    else tile = B(Col(4, pic, name), () => { got = x.pose; d.Close(); }, "card", x.name + (x.pose.tags?.Count > 0 ? ": " + string.Join(", ", x.pose.tags) : ""));
                    tile.Width = 176; tile.Margin = new Thickness(0, 0, 8, 8); AutomationProperties.SetName(tile, x.name); w.Children.Add(tile);
                }
                box.Content = mine.Count == 0 ? Soft("You have no saved poses yet. Import some from pictures, or press Save pose on a picture you made.") : w.Children.Count == 0 ? (object)Soft("No pose has that name.") : new ScrollViewer { Content = w, Height = Math.Min(480, 200 * Math.Ceiling(w.Children.Count / 4.0)), VerticalScrollBarVisibility = ScrollBarVisibility.Auto }; feet();
            }
            draw(); var search = Box("", v => { find = v; draw(); }, "Find a pose by name");
            return Col(14, Bar(B(T("Import pictures", "dark", 14, true), () => import(PosePictures()), "main", "Choose many pictures at once. The app finds the pose in each of them"), B("Import a folder", () => import(PoseFolder()), "", "Every picture in a folder, and in the folders inside it")),
                mine.Count > 8 ? search : null, mine.Count > 0 ? Soft("Click a pose to use it.") : null, box, foot);
        }, 790).ShowDialog();
        return got;
    }
    /// Finds the pose in every picture, lets the person check them, and saves the ticked ones. Gives how many were saved
    public async Task<int> ImportPoses(List<string> files)
    {
        int saved = 0, more = files.Count - PosesAtOnce; files = files.Take(PosesAtOnce).ToList(); bool stop = false; var rows = new List<(string file, PoseLook read, BitmapSource im, Func<string> name, Func<bool> on)>(); var bad = new List<string>(); var reasons = new List<string>(); string all = "";
        new Dialog("Import poses", d =>
        {
            var w = new WrapPanel(); var box = new ScrollViewer { Content = w, Height = 470, VerticalScrollBarVisibility = ScrollBarVisibility.Auto }; var say = Soft(""); var failed = Soft(""); failed.Visibility = Visibility.Collapsed; var bar = new ProgressBar { Maximum = files.Count, Height = 6 }; int done = 0; Button yes = null; var end = new ContentControl { Focusable = false };
            int ticked() => rows.Count(r => r.on());
            void count()
            {
                int n = ticked(); say.Text = done < files.Count && !stop ? $"Reading picture {done + 1} of {files.Count}. You can check the first ones meanwhile." : $"{Many(rows.Count, "pose")} found in {Many(done, "picture")}." + (more > 0 ? $" Only the first {PosesAtOnce} pictures were taken." : "");
                bar.Value = done; bar.Visibility = done < files.Count && !stop ? Visibility.Visible : Visibility.Collapsed; if (yes != null) { yes.Content = n == 1 ? "Save 1 pose" : $"Save {n} poses"; AutomationProperties.SetName(yes, (string)yes.Content); yes.IsEnabled = n > 0 && (stop || done == files.Count); }
                end.Content = stop || done == files.Count ? null : B("Stop reading", () => { stop = true; count(); }, "", "Keeps the poses that were found so far");
            }
            void add(string file, PoseLook r)
            {
                BitmapSource im = null; try { im = Pics.Decode(Convert.FromBase64String(r.look), 0); } catch (Exception e) when (e is NotSupportedException || e is FileFormatException || e is IOException) { }
                string name = Path.GetFileNameWithoutExtension(file).Replace('_', ' '); if (name.Length > 40) name = name.Substring(0, 40); bool on = r.points >= 12; var frame = new Border { Height = 176, HorizontalAlignment = HorizontalAlignment.Center };
                var tags = T("", "soft", 12); tags.TextWrapping = TextWrapping.Wrap; void show() { tags.Text = r.pose.tags?.Count > 0 ? string.Join(", ", r.pose.tags) : "No tags"; var b = new PoseBoard(r.pose, 176, true) { Picture = im, Place = new Rect(r.place[0], r.place[1], r.place[2], r.place[3]) }; if (b.Width > 164) b = new PoseBoard(r.pose, 176 * 164 / b.Width, true) { Picture = im, Place = b.Place }; b.Draw(); frame.Child = b; }
                show(); var tick = Tick(r.points >= 12 ? "Save" : "Save (check it)", on, v => { on = v; count(); }, r.points >= 12 ? "Save this pose" : "Only a part of the figure was found"); AutomationProperties.SetName(tick, "Save " + name);
                var look = B(frame, () => { AdjustPose(name, r, im); show(); }, "card", "Click to correct the pose"); AutomationProperties.SetName(look, "Correct " + name); var called = Box(name, v => name = v, "Name of this pose", 40); AutomationProperties.SetName(called, "Name of " + name);
                w.Children.Add(new Border { Child = Col(6, look, called, tags, tick), Width = 180, Margin = new Thickness(0, 0, 10, 14) }); rows.Add((file, r, im, () => name, () => on));
            }
            async Task go()
            {
                foreach (var f in files)
                {
                    if (stop) break; string why = null;
                    try
                    {
                        if (new FileInfo(f).Length > 60_000_000) why = "too big"; else { var raw = await Task.Run(() => Convert.ToBase64String(File.ReadAllBytes(f))); var r = await Api.Post<PoseLook>("/api/pose/read", new { image = raw, look = true }); if (stop) break; add(f, r); }
                    }
                    catch (Problem e) { why = e.Message; } catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { why = "can't be opened"; }
                    if (why != null) { bad.Add(Path.GetFileName(f)); reasons.Add(Path.GetFileName(f) + ": " + why); failed.Visibility = Visibility.Visible; failed.Text = $"{Many(bad.Count, "picture")} could not be used: " + string.Join(", ", bad.Take(6)) + (bad.Count > 6 ? $" and {bad.Count - 6} more" : "") + "."; failed.ToolTip = string.Join("\n", reasons.Take(40)); }
                    done++; count();
                }
                count();
            }
            yes = B("Save", async () =>
            {
                var send = rows.Where(r => r.on()).Select((r, i) => new { name = all.Trim() != "" ? $"{all.Trim()} {i + 1}" : r.name(), r.read.pose }).ToList(); if (send.Count == 0) return;
                saved = (await Api.Post<PosesSaved>("/api/poses/many", new { poses = send })).saved; d.Close(); Toast($"{Many(saved, "pose")} saved in My poses.");
            }, "main", "Saves the ticked poses in My poses"); d.Closed += (s, e) => stop = true; d.Loaded += (s, e) => Run(go); count();
            return Col(12, Soft("Only the pose is taken from a picture, and the picture itself is not kept. With several people in it, the largest one is used. Click a picture to correct its pose or its tags."), Field("One name for all (optional)", Box("", v => all = v, "For example Dance: they become Dance 1, Dance 2 and so on", 34)), Col(6, say, bar), box, failed, Bar(yes, end, B("Cancel", () => d.Close())));
        }, 830).ShowDialog();
        return saved;
    }
    /// One pose over its picture, to drag the points that are not right
    void AdjustPose(string name, PoseLook r, BitmapSource im)
    {
        var board = new PoseBoard(r.pose, 560) { Picture = im, Place = new Rect(r.place[0], r.place[1], r.place[2], r.place[3]) }; board.Draw();
        new Dialog("Correct " + name, d =>
        {
            var side = Col(12, Soft("Drag any point that is not right. Right-click a point to hide or show it."), Tick("Show the picture", true, v => { board.ShowPicture = v; board.Draw(); }), Tick("Arms and legs move along", true, v => board.Together = v), PoseTags(board, r.tagged), Bar(B("Done", () => { r.pose = board.Pose(); d.Close(); }, "main"), B("Cancel", () => d.Close()))); side.Width = 260;
            var mat = new Border { Child = board, HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Center, BorderBrush = Brush("line"), BorderThickness = new Thickness(1) }; DockPanel.SetDock(side, Dock.Right); return new DockPanel { Children = { side, mat } };
        }, 820).ShowDialog();
    }
}
