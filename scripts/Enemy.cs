using Godot;
using System;

public partial class Enemy : CharacterBody3D
{
	[Export] public EnemyData Data;
	private float _currentHealth;
	private Node3D _player;

	private static readonly StringName PlayerGroup = "player";
	private static readonly StringName IdleAnimation = "idle";
	private static readonly StringName WalkAnimation = "walk";
	private static readonly StringName AttackAnimation = "attack";
	private const float AnimationBlendTime = 0.2f;
	private const float GroundProbeHeight = 50.0f;

	private AnimationPlayer _animation;
	private bool _placedOnGround;

	public override void _Ready()
	{
		if (Data == null)
		{
			GD.PushWarning("Enemy: Data is null in _Ready!");
		}
		else
		{
			GD.Print($"Enemy: Data loaded: {Data.EnemyName}");
		}

		_animation = GetNodeOrNull<AnimationPlayer>("Model/AnimationPlayer");
		if (_animation == null)
		{
			GD.PushWarning("Enemy: Model/AnimationPlayer not found, the enemy will not animate");
		}

		// Initialize health with a safe fallback if Data is null
		_currentHealth = Data != null ? Data.MaxHealth : 100.0f;
	}

	public override void _PhysicsProcess(double delta)
	{
		if (Data == null) return;

		// Done on the first physics tick, when the terrain collision already exists.
		if (!_placedOnGround)
		{
			PlaceOnGround();
		}

		// Apply gravity
		Vector3 velocity = Velocity;
		if (!IsOnFloor())
		{
			velocity += GetGravity() * (float)delta;
		}

		// Simple AI logic
		Node3D player = GetPlayer();
		float distanceToPlayer = 0;

		if (player != null)
		{
			distanceToPlayer = GlobalPosition.DistanceTo(player.GlobalPosition);

			// AI only drives the horizontal velocity; vertical stays with gravity
			velocity.X = 0;
			velocity.Z = 0;

			if (distanceToPlayer <= Data.DetectionRange)
			{
				Vector3 toPlayer = player.GlobalPosition - GlobalPosition;
				toPlayer.Y = 0;
				Vector3 direction = toPlayer.Normalized();

				if (direction != Vector3.Zero)
				{
					// Face the player (-Z is forward in Godot)
					Rotation = new Vector3(0, Mathf.Atan2(-direction.X, -direction.Z), 0);
				}

				if (distanceToPlayer > Data.AttackRange)
				{
					velocity.X = direction.X * Data.MoveSpeed;
					velocity.Z = direction.Z * Data.MoveSpeed;
				}
			}
		}

		Velocity = velocity;

		MoveAndSlide();

		bool inAttackRange = player != null && distanceToPlayer <= Data.AttackRange;
		UpdateAnimation(inAttackRange);
	}

	// The group lookup runs only until a player is found, and again if that node is freed.
	private Node3D GetPlayer()
	{
		if (!IsInstanceValid(_player))
		{
			_player = GetTree().GetFirstNodeInGroup(PlayerGroup) as Node3D;
		}

		return _player;
	}

	// Moves the feet onto the surface below, so a spawn point above or under the terrain still works.
	private void PlaceOnGround()
	{
		_placedOnGround = true;

		Vector3 offset = Vector3.Up * GroundProbeHeight;
		var query = PhysicsRayQueryParameters3D.Create(GlobalPosition + offset, GlobalPosition - offset, CollisionMask);
		query.Exclude = new Godot.Collections.Array<Rid> { GetRid() };

		var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
		if (hit.Count > 0)
		{
			GlobalPosition = hit["position"].AsVector3();
		}
	}

	private void UpdateAnimation(bool inAttackRange)
	{
		if (_animation == null) return;

		// Let a started attack finish.
		if (_animation.CurrentAnimation == AttackAnimation && _animation.IsPlaying() && inAttackRange) return;

		StringName next = IdleAnimation;
		float speedScale = 1.0f;
		float groundSpeed = new Vector2(Velocity.X, Velocity.Z).Length();

		if (inAttackRange)
		{
			next = AttackAnimation;
		}
		else if (groundSpeed > 0.1f)
		{
			next = WalkAnimation;
			speedScale = groundSpeed / Data.WalkAnimationSpeed;
		}

		_animation.SpeedScale = speedScale;

		// The attack clip does not loop, so it is restarted once it ends.
		if (_animation.CurrentAnimation != next || !_animation.IsPlaying())
		{
			_animation.Play(next, AnimationBlendTime);
		}
	}

	public void TakeDamage(float amount)
	{
		_currentHealth -= amount;
		GD.Print($"{Data?.EnemyName ?? "Unknown Enemy"} took damage. Remaining HP: {_currentHealth}");

		if (_currentHealth <= 0)
		{
			GD.Print($"{Data?.EnemyName ?? "Unknown Enemy"} died.");
			QueueFree();
		}
	}
}
