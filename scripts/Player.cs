using Godot;
using System;

public partial class Player : CharacterBody3D
{
	// Emitted after every hit, so the HUD does not have to poll the value.
	[Signal] public delegate void HealthChangedEventHandler(float current, float max);
	[Signal] public delegate void DiedEventHandler();

	[Export] public float MaxHealth = 100.0f;
	[Export] public float WalkSpeed = 5.0f;
	[Export] public float SprintSpeed = 8.0f;
	[Export] public float JumpVelocity = 4.5f;
	[Export] public float MouseSensitivity = 0.002f;
	// Seconds between death and the level restart.
	[Export] public float RestartDelay = 1.5f;

	private static readonly StringName MoveLeftAction = "move_left";
	private static readonly StringName MoveRightAction = "move_right";
	private static readonly StringName MoveForwardAction = "move_forward";
	private static readonly StringName MoveBackAction = "move_back";
	private static readonly StringName JumpAction = "jump";

	public float CurrentHealth { get; private set; }
	public bool IsDead { get; private set; }

	private Node3D _head;
	private float _gravity = ProjectSettings.GetSetting("physics/3d/default_gravity").AsSingle();

	// Called when the node enters the scene tree for the first time.
	public override void _Ready()
	{
		// Get the Head node which will handle the vertical rotation of the camera.
		_head = GetNode<Node3D>("Head");
		CurrentHealth = MaxHealth;

		EnsureKeyAction(MoveLeftAction, Key.A);
		EnsureKeyAction(MoveRightAction, Key.D);
		EnsureKeyAction(MoveForwardAction, Key.W);
		EnsureKeyAction(MoveBackAction, Key.S);

		// Capture the mouse cursor.
		Input.MouseMode = Input.MouseModeEnum.Captured;
	}

	// Called every frame. 'delta' is the elapsed time since the previous frame.
	public override void _Process(double delta)
	{
	}

	// Called every physics frame. 'delta' is the elapsed time since the previous physics frame.
	public override void _PhysicsProcess(double delta)
	{
		Vector3 velocity = Velocity;

		// Add gravity if not on floor.
		if (!IsOnFloor())
		{
			velocity.Y -= _gravity * (float)delta;
		}

		// Handle jump.
		if (Input.IsActionJustPressed(JumpAction))
		{
			if (IsOnFloor())
			{
				velocity.Y = JumpVelocity;
			}
		}

		// Determine movement speed based on sprint input.
		float speed = Input.IsActionPressed("sprint") ? SprintSpeed : WalkSpeed;

		// Get input direction from WASD.
		Vector2 inputDir = Input.GetVector(MoveLeftAction, MoveRightAction, MoveForwardAction, MoveBackAction);
		Vector3 direction = (Transform.Basis * new Vector3(inputDir.X, 0, inputDir.Y)).Normalized();

		if (direction != Vector3.Zero)
		{
			velocity.X = direction.X * speed;
			velocity.Z = direction.Z * speed;
		}
		else
		{
			velocity.X = Mathf.MoveToward(Velocity.X, 0, speed);
			velocity.Z = Mathf.MoveToward(Velocity.Z, 0, speed);
		}

		Velocity = velocity;
		MoveAndSlide();
	}

	public void TakeDamage(float amount)
	{
		if (IsDead) return;

		CurrentHealth = Mathf.Max(CurrentHealth - amount, 0);
		GD.Print($"Player took damage. Remaining HP: {CurrentHealth}");
		EmitSignal(SignalName.HealthChanged, CurrentHealth, MaxHealth);

		if (CurrentHealth <= 0)
		{
			Die();
		}
	}

	private void Die()
	{
		IsDead = true;
		EmitSignal(SignalName.Died);

		// Stops movement, look and the weapon, because child nodes inherit the process mode.
		// KeepActive leaves the body in the physics world, otherwise Godot would remove it.
		DisableMode = DisableModeEnum.KeepActive;
		ProcessMode = ProcessModeEnum.Disabled;

		GetTree().CreateTimer(RestartDelay).Timeout += RestartLevel;
	}

	private void RestartLevel()
	{
		GetTree().ReloadCurrentScene();
	}

	// Registers the action at runtime unless it is already defined in the Input Map.
	private static void EnsureKeyAction(StringName action, Key key)
	{
		if (InputMap.HasAction(action))
			return;

		InputMap.AddAction(action);
		// Physical keycode keeps the WASD position on any keyboard layout.
		InputMap.ActionAddEvent(action, new InputEventKey { PhysicalKeycode = key });
	}

	// Handle input events.
	public override void _Input(InputEvent @event)
	{
		// Handle mouse motion for looking around.
		if (@event is InputEventMouseMotion mouseMotion)
		{
			// Rotate the player horizontally (around Y axis).
			RotateY(-mouseMotion.Relative.X * MouseSensitivity);

			// Rotate the head node vertically (around X axis).
			_head.RotateX(-mouseMotion.Relative.Y * MouseSensitivity);

			// Clamp the vertical rotation to prevent flipping.
			Vector3 rot = _head.RotationDegrees;
			rot.X = Mathf.Clamp(rot.X, -80f, 80f);
			_head.RotationDegrees = rot;
		}

		// Toggle mouse capture on Esc.
		if (Input.IsActionJustPressed("ui_cancel"))
		{
			Input.MouseMode = Input.MouseMode == Input.MouseModeEnum.Captured 
				? Input.MouseModeEnum.Visible 
				: Input.MouseModeEnum.Captured;
		}
	}
}
