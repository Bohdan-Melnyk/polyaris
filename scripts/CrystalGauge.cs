using Godot;

// A crystal-shaped gauge, filled from the bottom up.
// _Draw() runs only after QueueRedraw() and Godot keeps the result, so an unchanged gauge costs no script time.
public partial class CrystalGauge : Control
{
    private const float OutlineWidth = 1.5f;

    private static readonly Color FillColor = new("#3A6EE8");
    private static readonly Color FacetColor = new(1, 1, 1, 0.25f);
    private static readonly Color EmptyColor = new(0.05f, 0.05f, 0.08f, 0.55f);
    private static readonly Color OutlineColor = new(0.95f, 0.9f, 0.8f, 0.9f);

    // Corners of the crystal as fractions of the control size, clockwise from the top.
    private static readonly Vector2[] Corners =
    {
        new(0.5f, 0), new(1, 0.22f), new(1, 0.72f), new(0.5f, 1), new(0, 0.72f), new(0, 0.22f)
    };

    private float _fill;

    // From 0 (empty) to 1 (full).
    public float Fill
    {
        get => _fill;
        set
        {
            float fill = Mathf.Clamp(value, 0, 1);
            if (fill == _fill) return;

            _fill = fill;
            QueueRedraw();
        }
    }

    public override void _Draw()
    {
        var shape = new Vector2[Corners.Length];
        for (int i = 0; i < shape.Length; i++)
        {
            shape[i] = Corners[i] * Size;
        }

        DrawColoredPolygon(shape, EmptyColor);

        if (_fill > 0)
        {
            float level = Size.Y * (1 - _fill);
            Vector2[] filledArea = { new(0, level), new(Size.X, level), Size, new(0, Size.Y) };
            foreach (Vector2[] part in Geometry2D.IntersectPolygons(shape, filledArea))
            {
                DrawColoredPolygon(part, FillColor);
            }
        }

        // One edge between two facets makes the flat shape read as a crystal.
        var facet = new Vector2(Size.X * 0.35f, Size.Y * 0.25f);
        DrawLine(shape[0], facet, FacetColor, OutlineWidth, true);
        DrawLine(facet, new Vector2(facet.X, Size.Y * 0.75f), FacetColor, OutlineWidth, true);
        DrawLine(new Vector2(facet.X, Size.Y * 0.75f), shape[3], FacetColor, OutlineWidth, true);

        // DrawPolyline does not close the shape by itself.
        DrawPolyline([.. shape, shape[0]], OutlineColor, OutlineWidth, true);
    }
}
