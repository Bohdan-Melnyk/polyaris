using Godot;
using System;

public partial class Enemy : CharacterBody3D
{
	[Export] public EnemyData Data;
	private float _currentHealth;
	private Player _player;

	private static readonly StringName PlayerGroup = "player";
	private static readonly StringName IdleAnimation = "idle";
	private static readonly StringName WalkAnimation = "walk";
	private static readonly StringName AttackAnimation = "attack";
	private const float AnimationBlendTime = 0.2f;
	private const float GroundProbeHeight = 50.0f;

	private AnimationPlayer _animation;
	private bool _placedOnGround;

	private bool _isAttacking;
	private bool _hitChecked;
	private float _attackTime;
	private float _attackDuration;
	private float _cooldownLeft;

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

		if (Data != null)
		{
			// The attack lasts as long as its clip, but never ends before the hit.
			_attackDuration = Data.AttackHitTime;
			if (_animation != null && _animation.HasAnimation(AttackAnimation))
			{
				_attackDuration = Mathf.Max(_attackDuration, (float)_animation.GetAnimation(AttackAnimation).Length);
			}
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

		// AI only drives the horizontal velocity; vertical stays with gravity
		velocity.X = 0;
		velocity.Z = 0;

		Player player = GetPlayer();
		if (_isAttacking)
		{
			UpdateAttack((float)delta, player);
		}
		else
		{
			_cooldownLeft = Mathf.Max(_cooldownLeft - (float)delta, 0);

			if (player != null && !player.IsDead)
			{
				Vector3 direction = ChasePlayer(player);
				velocity.X = direction.X * Data.MoveSpeed;
				velocity.Z = direction.Z * Data.MoveSpeed;
			}
		}

		Velocity = velocity;

		MoveAndSlide();

		UpdateAnimation();
	}

	// Turns to the player, starts an attack when close enough and returns the direction to walk in.
	private Vector3 ChasePlayer(Player player)
	{
		float distance = GlobalPosition.DistanceTo(player.GlobalPosition);
		if (distance > Data.DetectionRange) return Vector3.Zero;

		Vector3 toPlayer = player.GlobalPosition - GlobalPosition;
		toPlayer.Y = 0;
		Vector3 direction = toPlayer.Normalized();

		if (direction != Vector3.Zero)
		{
			// Face the player (-Z is forward in Godot)
			Rotation = new Vector3(0, Mathf.Atan2(-direction.X, -direction.Z), 0);
		}

		if (_cooldownLeft > 0) return Vector3.Zero;
		if (distance > Data.AttackRange) return direction;

		StartAttack();
		return Vector3.Zero;
	}

	private void StartAttack()
	{
		_isAttacking = true;
		_hitChecked = false;
		_attackTime = 0;

		if (_animation != null)
		{
			_animation.SpeedScale = 1.0f;
			_animation.Play(AttackAnimation, AnimationBlendTime);
			_animation.Seek(0);
		}
	}

	// The facing stays locked during the whole attack, so the player can sidestep the blow.
	private void UpdateAttack(float delta, Player player)
	{
		_attackTime += delta;

		if (!_hitChecked && _attackTime >= Data.AttackHitTime)
		{
			_hitChecked = true;
			if (player != null && IsInReach(player))
			{
				player.TakeDamage(Data.AttackDamage);
			}
		}

		if (_attackTime >= _attackDuration)
		{
			_isAttacking = false;
			_cooldownLeft = Data.AttackCooldown;
		}
	}

	private bool IsInReach(Player player)
	{
		Vector3 toPlayer = player.GlobalPosition - GlobalPosition;
		if (toPlayer.Length() > Data.AttackReach) return false;

		toPlayer.Y = 0;
		Vector3 forward = -GlobalBasis.Z;
		return forward.AngleTo(toPlayer) <= Mathf.DegToRad(Data.AttackAngle);
	}

	// The group lookup runs only until a player is found, and again if that node is freed.
	private Player GetPlayer()
	{
		if (!IsInstanceValid(_player))
		{
			_player = GetTree().GetFirstNodeInGroup(PlayerGroup) as Player;
		}

		return _player;
	}

	// Moves the feet onto the surface below, so a spawn point above or under the terrain still works.
	private void PlaceOnGround()
	{
		_placedOnGround = true;

		Vector3 offset = Vector3.Up * GroundProbeHeight;
		var query = PhysicsRayQueryParameters3D.Create(GlobalPosition + offset, GlobalPosition - offset, Layers.World);

		var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
		if (hit.Count > 0)
		{
			GlobalPosition = hit["position"].AsVector3();
		}
	}

	private void UpdateAnimation()
	{
		// StartAttack() plays the attack clip, and it is never interrupted.
		if (_animation == null || _isAttacking) return;

		StringName next = IdleAnimation;
		float speedScale = 1.0f;
		float groundSpeed = new Vector2(Velocity.X, Velocity.Z).Length();

		if (groundSpeed > 0.1f)
		{
			next = WalkAnimation;
			speedScale = groundSpeed / Data.WalkAnimationSpeed;
		}

		_animation.SpeedScale = speedScale;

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
