using Godot;
using System.Collections.Generic;
using System.Text;

// Minimal HUD: crosshair, mana crystals, weapon state and health after a hit.
// CanvasLayer draws in screen space, on top of the 3D view (similar to an HTML overlay).
// Everything updates from signals, nothing runs per frame.
public partial class WeaponHud : CanvasLayer
{
    private const int Margin = 24;
    private const float CrosshairSize = 4;
    // Distance from the crosshair down to the state text.
    private const float StatusOffset = 56;
    // Seconds the health bar stays after a hit, and then fades out.
    private const float HealthHoldTime = 3.0f;
    private const float HealthFadeTime = 1.0f;
    private const Key DebugKey = Key.F3;

    private static readonly StringName PlayerGroup = "player";
    private static readonly Vector2 CrystalSize = new(30, 84);
    private static readonly Vector2 SpareCrystalSize = new(16, 42);
    private static readonly Vector2 HealthBarSize = new(180, 8);
    private static readonly Color HealthColor = new("#8A4630");
    private static readonly Color BackgroundColor = new(0.05f, 0.05f, 0.08f, 0.55f);

    private readonly List<CrystalGauge> _spares = new();

    private WeaponController _weapon;
    private Player _player;
    private HBoxContainer _crystalRow;
    private CrystalGauge _crystal;
    private ProgressBar _healthBar;
    private Tween _healthFade;
    private Label _status;
    private Label _debug;

    public override void _Ready()
    {
        BuildLayout();

        _player = GetTree().GetFirstNodeInGroup(PlayerGroup) as Player;
        if (_player != null)
        {
            _player.HealthChanged += ShowHealth;
        }
        else
        {
            GD.PushWarning("WeaponHud: no Player in the scene.");
        }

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
        if (IsInstanceValid(_player))
        {
            _player.HealthChanged -= ShowHealth;
        }
    }

    public override void _UnhandledKeyInput(InputEvent @event)
    {
        if (_weapon != null && @event is InputEventKey { Pressed: true, Echo: false, PhysicalKeycode: DebugKey })
        {
            _debug.Visible = !_debug.Visible;
            Refresh();
        }
    }

    private void BuildLayout()
    {
        var root = new Control { MouseFilter = Control.MouseFilterEnum.Ignore };
        AddChild(root);
        root.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);

        AddCrosshair(root);

        _status = AddLabel(root, 18);
        _status.HorizontalAlignment = HorizontalAlignment.Center;
        _status.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.Center);
        // Grow in both directions, so the text stays centered whatever its length is.
        _status.GrowHorizontal = Control.GrowDirection.Both;
        _status.OffsetTop = StatusOffset;
        _status.OffsetBottom = StatusOffset;

        // The bottom-left corner: the weapon model covers the right one.
        var box = new VBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        root.AddChild(box);
        box.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.BottomLeft, Control.LayoutPresetMode.Minsize, Margin);
        box.GrowVertical = Control.GrowDirection.Begin;
        box.AddThemeConstantOverride("separation", 12);

        AddHealthBar(box);

        _crystalRow = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        _crystalRow.AddThemeConstantOverride("separation", 8);
        box.AddChild(_crystalRow);
        _crystal = AddCrystal(CrystalSize);

        _debug = AddLabel(root, 13);
        _debug.Position = new Vector2(Margin, Margin);
        _debug.Visible = false;
    }

    private static void AddCrosshair(Control parent)
    {
        // The dark border keeps the dot visible against the sky.
        var style = new StyleBoxFlat { BgColor = Colors.White, BorderColor = new Color(0, 0, 0, 0.6f) };
        style.SetBorderWidthAll(1);
        style.SetCornerRadiusAll(3);

        var dot = new Panel { MouseFilter = Control.MouseFilterEnum.Ignore };
        dot.AddThemeStyleboxOverride("panel", style);
        parent.AddChild(dot);
        dot.SetAnchorsPreset(Control.LayoutPreset.Center);
        float half = CrosshairSize / 2 + 1;
        dot.OffsetLeft = -half;
        dot.OffsetTop = -half;
        dot.OffsetRight = half;
        dot.OffsetBottom = half;
    }

    private void AddHealthBar(Container parent)
    {
        _healthBar = new ProgressBar
        {
            ShowPercentage = false,
            CustomMinimumSize = HealthBarSize,
            SizeFlagsHorizontal = Control.SizeFlags.ShrinkBegin,
            MouseFilter = Control.MouseFilterEnum.Ignore,
            // Transparent instead of hidden, so the layout does not jump.
            Modulate = Colors.Transparent
        };
        _healthBar.AddThemeStyleboxOverride("background", new StyleBoxFlat { BgColor = BackgroundColor });
        _healthBar.AddThemeStyleboxOverride("fill", new StyleBoxFlat { BgColor = HealthColor });
        parent.AddChild(_healthBar);
    }

    private CrystalGauge AddCrystal(Vector2 size)
    {
        var crystal = new CrystalGauge
        {
            CustomMinimumSize = size,
            SizeFlagsVertical = Control.SizeFlags.ShrinkEnd,
            MouseFilter = Control.MouseFilterEnum.Ignore
        };
        _crystalRow.AddChild(crystal);
        return crystal;
    }

    private static Label AddLabel(Control parent, int fontSize)
    {
        var label = new Label();
        label.AddThemeFontSizeOverride("font_size", fontSize);
        // Dark outline keeps text readable against a bright landscape.
        label.AddThemeColorOverride("font_outline_color", Colors.Black);
        label.AddThemeConstantOverride("outline_size", 4);
        parent.AddChild(label);
        return label;
    }

    private void ShowHealth(float current, float max)
    {
        _healthBar.MaxValue = max;
        _healthBar.Value = current;
        _healthBar.Modulate = Colors.White;

        // A new hit restarts the countdown.
        _healthFade?.Kill();
        _healthFade = CreateTween();
        _healthFade.TweenInterval(HealthHoldTime);
        _healthFade.TweenProperty(_healthBar, "modulate:a", 0.0f, HealthFadeTime);
    }

    private void Refresh()
    {
        WeaponData data = _weapon.Data;
        if (data == null) return;

        // Spare crystals have the same capacity as the loaded one.
        float capacity = _weapon.Capacity;
        _crystal.Fill = capacity > 0 ? _weapon.CurrentMana / capacity : 0;

        while (_spares.Count < _weapon.SpareCount)
        {
            _spares.Add(AddCrystal(SpareCrystalSize));
        }
        for (int i = 0; i < _spares.Count; i++)
        {
            _spares[i].Fill = capacity > 0 ? _weapon.GetSpareMana(i) / capacity : 0;
        }

        if (_weapon.IsReloading) _status.Text = "Перезарядка";
        else if (_weapon.CurrentMana < data.ManaCost) _status.Text = "Кристал порожній";
        else _status.Text = "";

        if (_debug.Visible) RefreshDebug(data);
    }

    private void RefreshDebug(WeaponData data)
    {
        var text = new StringBuilder();
        text.Append($"{data.WeaponName}  MANA {_weapon.CurrentMana:0} / {_weapon.Capacity:0}  SPARES");
        for (int i = 0; i < _weapon.SpareCount; i++)
        {
            text.Append($" [{_weapon.GetSpareMana(i):0}]");
        }
        text.Append($"\nDMG {data.Damage:0}  COST {data.ManaCost:0}  RANGE {data.Range:0} m  NOISE {data.NoiseRadius:0} m");
        _debug.Text = text.ToString();
    }
}
