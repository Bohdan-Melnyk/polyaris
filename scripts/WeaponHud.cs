using Godot;
using System.Text;

// Minimal weapon readout in the bottom-right corner.
// CanvasLayer draws in screen space, on top of the 3D view (similar to an HTML overlay).
public partial class WeaponHud : CanvasLayer
{
    private const int Margin = 24;

    private WeaponController _weapon;
    private Label _name;
    private Label _mana;
    private ProgressBar _manaBar;
    private Label _spares;
    private Label _stats;
    private Label _status;

    public override void _Ready()
    {
        BuildLayout();

        _weapon = GetTree().GetFirstNodeInGroup(WeaponController.GroupName) as WeaponController;
        if (_weapon == null)
        {
            GD.PushWarning("WeaponHud: no WeaponController in the scene.");
            Visible = false;
            return;
        }

        _weapon.StateChanged += Refresh;
        // Deferred, so the controller has run its _Ready() regardless of the node order.
        CallDeferred(MethodName.Refresh);
    }

    public override void _ExitTree()
    {
        // C# event subscriptions to custom signals are not removed automatically.
        if (IsInstanceValid(_weapon))
        {
            _weapon.StateChanged -= Refresh;
        }
    }

    private void BuildLayout()
    {
        var box = new VBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        AddChild(box);
        box.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.BottomRight, Control.LayoutPresetMode.Minsize, Margin);
        // Grow up and to the left, so longer text stays on screen.
        box.GrowHorizontal = Control.GrowDirection.Begin;
        box.GrowVertical = Control.GrowDirection.Begin;

        _status = AddLabel(box, 16);
        _name = AddLabel(box, 20);
        _mana = AddLabel(box, 28);

        _manaBar = new ProgressBar
        {
            ShowPercentage = false,
            CustomMinimumSize = new Vector2(260, 8),
            MouseFilter = Control.MouseFilterEnum.Ignore
        };
        box.AddChild(_manaBar);

        _spares = AddLabel(box, 16);
        _stats = AddLabel(box, 13);
    }

    private static Label AddLabel(Container parent, int fontSize)
    {
        var label = new Label { HorizontalAlignment = HorizontalAlignment.Right };
        label.AddThemeFontSizeOverride("font_size", fontSize);
        // Dark outline keeps text readable against a bright landscape.
        label.AddThemeColorOverride("font_outline_color", Colors.Black);
        label.AddThemeConstantOverride("outline_size", 4);
        parent.AddChild(label);
        return label;
    }

    private void Refresh()
    {
        WeaponData data = _weapon.Data;
        if (data == null) return;

        _name.Text = data.WeaponName;
        _mana.Text = $"{_weapon.CurrentMana:0} / {_weapon.Capacity:0}";
        _manaBar.MaxValue = _weapon.Capacity;
        _manaBar.Value = _weapon.CurrentMana;
        _stats.Text = $"DMG {data.Damage:0}  COST {data.ManaCost:0}  RANGE {data.Range:0} m  NOISE {data.NoiseRadius:0} m";

        var spares = new StringBuilder("Spares:");
        for (int i = 0; i < _weapon.SpareCount; i++)
        {
            spares.Append(' ').Append('[').Append(_weapon.GetSpareMana(i).ToString("0")).Append(']');
        }
        _spares.Text = spares.ToString();

        if (_weapon.IsReloading) _status.Text = "RELOADING...";
        else if (_weapon.CurrentMana < data.ManaCost) _status.Text = "CRYSTAL EMPTY";
        else _status.Text = "";
    }
}
