using Godot;
using System;

public partial class Player : CharacterBody3D
{
	[Export] public float WalkSpeed = 5.0f;
	[Export] public float SprintSpeed = 8.0f;
	[Export] public float JumpVelocity = 4.5f;
	[Export] public float MouseSensitivity = 0.002f;

	private Node3D _head;
	private float _gravity = ProjectSettings.GetSetting("physics/3d/default_gravity").AsSingle();

	// Called when the node enters the scene tree for the first time.
	public override void _Ready()
	{
		// Get the Head node which will handle the vertical rotation of the camera.
		_head = GetNode<Node3D>("Head");
		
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
		if (Input.IsActionJustPressed("ui_accept"))
		{
			if (IsOnFloor())
			{
				velocity.Y = JumpVelocity;
			}
		}

		// Determine movement speed based on sprint input.
		float speed = Input.IsActionPressed("sprint") ? SprintSpeed : WalkSpeed;

		// Get input direction from WASD / Arrows.
		Vector2 inputDir = Input.GetVector("ui_left", "ui_right", "ui_up", "ui_down");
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
