// One physical crystal with its own charge.
// The charge is not stored in ManaCrystalData: Godot shares one Resource instance between all users.
public class ManaCrystal
{
    public ManaCrystalData Data { get; }
    public float CurrentMana { get; private set; }

    public ManaCrystal(ManaCrystalData data)
    {
        Data = data;
        CurrentMana = data.Capacity;
    }

    public bool TryDrain(float amount)
    {
        if (CurrentMana < amount) return false;

        CurrentMana -= amount;
        return true;
    }
}
