using Godot;
using System;

public partial class WeaponController : Node3D
{
	// Emitted after every successful shot, so other systems can react to the noise.
	[Signal] public delegate void ShotFiredEventHandler(Vector3 position, float noiseRadius);
	// Emitted when anything the HUD displays changes: mana, crystals or reload state.
	[Signal] public delegate void StateChangedEventHandler();

	public const string GroupName = "weapon_controller";

	[Export] public WeaponData Data;
	[Export] public PackedScene ProjectileScene;

	// The crystal type this weapon starts with, and how many full spares the player carries.
	[Export] public ManaCrystalData CrystalData;
	[Export] public int SpareCrystals = 2;

	// StringName is Godot's interned string; caching it avoids an allocation on every input event.
	private static readonly StringName ReloadAction = "reload";

	// Every weapon model marks the end of its barrel with a node of this name.
	private const string MuzzleName = "Muzzle";
	// Cosine of the largest angle between the view and a shot from the muzzle (about 25 degrees).
	// The angle only gets this big when the target is right in front of the barrel.
	private const float MinMuzzleAlignment = 0.9f;

	private Node3D _muzzle;
	private ManaCrystal _crystal;
	private ManaCrystal[] _spares;
	private bool _hasReloadAction;
	private double _reloadTimeLeft = 0;
	private int _reloadIndex;
	private double _lastShotTime = 0;

	public float CurrentMana => _crystal?.CurrentMana ?? 0;
	public float Capacity => _crystal?.Data.Capacity ?? 0;
	public int SpareCount => _spares?.Length ?? 0;
	public float GetSpareMana(int index) => _spares[index].CurrentMana;
	public bool IsReloading => _reloadTimeLeft > 0;

	// _EnterTree runs for the whole scene before any _Ready, so the HUD can find this node there.
	public override void _EnterTree()
	{
		AddToGroup(GroupName);
	}

	public override void _Ready()
	{
		if (Data == null)
		{
			GD.PrintErr("WeaponData is not assigned in WeaponController!");
		}

		if (CrystalData != null)
		{
			_crystal = new ManaCrystal(CrystalData);
			_spares = new ManaCrystal[Mathf.Max(SpareCrystals, 0)];
			for (int i = 0; i < _spares.Length; i++)
			{
				_spares[i] = new ManaCrystal(CrystalData);
			}
		}
		else
		{
			GD.PrintErr("ManaCrystalData is not assigned in WeaponController!");
		}

		_muzzle = FindChild(MuzzleName) as Node3D;
		if (_muzzle == null)
		{
			GD.PushWarning("WeaponController: no 'Muzzle' node in the weapon model, shots start at the camera.");
		}

		_hasReloadAction = InputMap.HasAction(ReloadAction);
		if (!_hasReloadAction)
		{
			GD.PushWarning("Input action 'reload' is missing in the Input Map.");
		}
	}

	public override void _PhysicsProcess(double delta)
	{
		if (_reloadTimeLeft <= 0) return;

		_reloadTimeLeft -= delta;
		if (_reloadTimeLeft <= 0)
		{
			FinishReload();
		}
	}

	public override void _Input(InputEvent @event)
	{
		if (@event is InputEventMouseButton mouseEvent && mouseEvent.ButtonIndex == MouseButton.Left && mouseEvent.Pressed)
		{
			TryShoot();
		}
		else if (_hasReloadAction && @event.IsActionPressed(ReloadAction))
		{
			StartReload();
		}
	}

	private void TryShoot()
	{
		if (Data == null || _crystal == null || _reloadTimeLeft > 0) return;

		double currentTime = Time.GetTicksMsec() / 1000.0;

		if (currentTime - _lastShotTime >= Data.FireCooldown && _crystal.TryDrain(Data.ManaCost))
		{
			_lastShotTime = currentTime;

			if (ProjectileScene != null)
			{
				Node3D projectile = ProjectileScene.Instantiate<Node3D>();
				Vector3 origin = GlobalPosition;
				if (projectile is Projectile p)
				{
					p.Speed = Data.ProjectileSpeed;
					p.Range = Data.Range;
					p.Damage = Data.Damage;
					// Owner is the root node of the scene this node was saved in (Player).
					p.Shooter = Owner as Node3D;
					(origin, p.Direction) = GetShotPath(p);
				}

				// AddChild() triggers the projectile's _Ready(), so its fields are set above.
				GetTree().CurrentScene.AddChild(projectile);
				projectile.GlobalTransform = new Transform3D(GlobalBasis, origin);
			}
			else
			{
				GD.PushWarning("ProjectileScene is null, skipping spawn.");
			}

			EmitSignal(SignalName.ShotFired, GlobalPosition, Data.NoiseRadius);
			EmitSignal(SignalName.StateChanged);
		}
	}

	// The shot leaves the muzzle but flies to the point under the crosshair.
	// This node sits at the camera, so its own transform is the player's line of sight.
	private (Vector3 Origin, Vector3 Direction) GetShotPath(Projectile projectile)
	{
		Vector3 eye = GlobalPosition;
		Vector3 forward = -GlobalBasis.Z.Normalized();
		if (_muzzle == null) return (eye, forward);

		PhysicsDirectSpaceState3D space = GetWorld3D().DirectSpaceState;
		Vector3 muzzle = _muzzle.GlobalPosition;

		// The model has no collision, so up close the barrel can be inside a wall or an enemy.
		// Shooting from there would skip that obstacle, so the shot starts at the camera instead.
		var clearance = new PhysicsShapeQueryParameters3D
		{
			Shape = projectile.HitShape,
			Transform = new Transform3D(Basis.Identity, eye),
			Motion = muzzle - eye,
			CollisionMask = projectile.CollisionMask,
		};
		// CastMotion returns how far the shape can move, as a fraction of Motion; 1 means a free path.
		if (space.CastMotion(clearance)[0] < 1.0f) return (eye, forward);

		Vector3 target = eye + forward * Data.Range;
		var hit = space.IntersectRay(PhysicsRayQueryParameters3D.Create(eye, target, projectile.CollisionMask));
		if (hit.Count > 0)
		{
			target = hit["position"].AsVector3();
		}

		Vector3 direction = (target - muzzle).Normalized();
		return direction.Dot(forward) < MinMuzzleAlignment ? (eye, forward) : (muzzle, direction);
	}

	private void StartReload()
	{
		if (Data == null || _crystal == null || _reloadTimeLeft > 0) return;

		// Pick the fullest spare, but only if it holds more mana than the current crystal.
		int best = -1;
		float bestMana = _crystal.CurrentMana;
		for (int i = 0; i < _spares.Length; i++)
		{
			if (_spares[i].CurrentMana > bestMana)
			{
				best = i;
				bestMana = _spares[i].CurrentMana;
			}
		}

		if (best < 0) return;

		_reloadIndex = best;
		_reloadTimeLeft = Data.ReloadTime;
		EmitSignal(SignalName.StateChanged);

		if (_reloadTimeLeft <= 0)
		{
			FinishReload();
		}
	}

	private void FinishReload()
	{
		// The removed crystal keeps its charge and goes back to the spares.
		(_crystal, _spares[_reloadIndex]) = (_spares[_reloadIndex], _crystal);
		// The timer can end slightly below zero; IsReloading must already be false for listeners.
		_reloadTimeLeft = 0;
		EmitSignal(SignalName.StateChanged);
	}
}
