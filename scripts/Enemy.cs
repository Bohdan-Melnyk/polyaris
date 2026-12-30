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
	private static readonly StringName CrouchAnimation = "crouch";
	private static readonly StringName CrouchAttackAnimation = "crouch_attack";
	private const float AnimationBlendTime = 0.2f;
	private const float GroundProbeHeight = 50.0f;
	private const float CrouchBlendTime = 0.4f;
	// Keeps the crouched body alive when it is blocked; at 0 the blend would freeze too.
	private const float MinCrouchPlayback = 0.3f;
	private const float StanceCheckInterval = 0.1f;
	// The ceiling must stay clear this long before the enemy stands up, so its back leaves the passage first.
	private const float StandUpDelay = 0.4f;
	// The probes are a bit thinner than the body and start above small bumps of the ground.
	private const float ProbeSkin = 0.05f;
	private const float ProbeGroundGap = 0.3f;

	private AnimationPlayer _animation;
	private bool _placedOnGround;

	private bool _isAttacking;
	private bool _hitChecked;
	private float _attackTime;
	private float _attackHitTime;
	private float _attackDuration;
	private float _cooldownLeft;

	private CollisionShape3D _collision;
	private CapsuleShape3D _capsule;
	private float _standHeight;
	private PhysicsShapeQueryParameters3D _standProbe;
	private PhysicsShapeQueryParameters3D _crouchProbe;
	private bool _canCrouch;
	private bool _canCrouchAttack;
	private bool _isCrouching;
	private float _stanceCheckLeft;
	private float _clearTime;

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

		SetupCrouch();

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

			Vector3 direction = Vector3.Zero;
			if (player != null && !player.IsDead)
			{
				direction = ChasePlayer(player);
			}

			// Between two low attacks the enemy stays down instead of bobbing up and squatting again.
			bool holdsStance = _isCrouching && _cooldownLeft > 0;
			if (!_isAttacking && !holdsStance)
			{
				UpdateStance(direction, (float)delta);
			}

			float speed = _isCrouching ? Data.CrouchSpeed : Data.MoveSpeed;
			velocity.X = direction.X * speed;
			velocity.Z = direction.Z * speed;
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

		// The normal attack straightens the body, so under a low ceiling only the low one fits.
		bool isLow = _canCrouch && IsCeilingLow(direction * Data.AttackHeadroom);
		// Until it is down (or if it has no low attack) the enemy keeps coming.
		if (isLow && !(_isCrouching && _canCrouchAttack)) return direction;

		StartAttack(isLow);
		return Vector3.Zero;
	}

	private void StartAttack(bool isLow)
	{
		StringName clip = isLow ? CrouchAttackAnimation : AttackAnimation;

		SetCrouching(isLow);
		_isAttacking = true;
		_hitChecked = false;
		_attackTime = 0;
		_attackHitTime = isLow ? Data.CrouchAttackHitTime : Data.AttackHitTime;
		_attackDuration = _attackHitTime;

		if (_animation != null && _animation.HasAnimation(clip))
		{
			// The attack lasts as long as its clip, but never ends before the hit.
			_attackDuration = Mathf.Max(_attackDuration, (float)_animation.GetAnimation(clip).Length);
			_animation.SpeedScale = 1.0f;
			_animation.Play(clip, AnimationBlendTime);
			_animation.Seek(0);
		}
	}

	// The facing stays locked during the whole attack, so the player can sidestep the blow.
	private void UpdateAttack(float delta, Player player)
	{
		_attackTime += delta;

		if (!_hitChecked && _attackTime >= _attackHitTime)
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

	private void SetupCrouch()
	{
		_collision = GetNodeOrNull<CollisionShape3D>("CollisionShape3D");
		if (Data == null || Data.CrouchHeight <= 0 || _collision?.Shape is not CapsuleShape3D capsule) return;
		if (_animation == null || !_animation.HasAnimation(CrouchAnimation)) return;

		_standHeight = capsule.Height;
		if (Data.CrouchHeight >= _standHeight) return;

		// Sub-resources are shared by all instances of the scene, so every enemy needs its own capsule to resize.
		_capsule = (CapsuleShape3D)capsule.Duplicate();
		_collision.Shape = _capsule;

		_standProbe = CreateProbe(_standHeight);
		_crouchProbe = CreateProbe(Data.CrouchHeight);
		_canCrouch = true;
		_canCrouchAttack = _animation.HasAnimation(CrouchAttackAnimation);
	}

	private PhysicsShapeQueryParameters3D CreateProbe(float bodyHeight)
	{
		return new PhysicsShapeQueryParameters3D
		{
			Shape = new CapsuleShape3D { Radius = _capsule.Radius - ProbeSkin, Height = bodyHeight - ProbeGroundGap },
			CollisionMask = Layers.World,
		};
	}

	// Squats before a passage that is too low to walk through, and stands up after it.
	private void UpdateStance(Vector3 direction, float delta)
	{
		if (!_canCrouch) return;

		_stanceCheckLeft -= delta;
		if (_stanceCheckLeft > 0) return;
		_stanceCheckLeft = StanceCheckInterval;

		Vector3 motion = direction * Data.CrouchLookAhead;
		if (!_isCrouching)
		{
			SetCrouching(IsCeilingLow(motion));
			return;
		}

		// Stays down while anything is ahead, so brushing the side of the passage does not make it stand up.
		bool isClear = !Overlaps(_standProbe, _standHeight) && !IsPathBlocked(_standProbe, _standHeight, motion);
		_clearTime = isClear ? _clearTime + StanceCheckInterval : 0;
		if (_clearTime >= StandUpDelay)
		{
			SetCrouching(false);
		}
	}

	// True when the enemy has to be crouched here or along the motion. A plain wall blocks both heights, so it is false.
	private bool IsCeilingLow(Vector3 motion)
	{
		if (_isCrouching && Overlaps(_standProbe, _standHeight)) return true;

		return IsPathBlocked(_standProbe, _standHeight, motion) && !IsPathBlocked(_crouchProbe, Data.CrouchHeight, motion);
	}

	private bool Overlaps(PhysicsShapeQueryParameters3D probe, float bodyHeight)
	{
		PlaceProbe(probe, bodyHeight, Vector3.Zero);
		return GetWorld3D().DirectSpaceState.IntersectShape(probe, 1).Count > 0;
	}

	private bool IsPathBlocked(PhysicsShapeQueryParameters3D probe, float bodyHeight, Vector3 motion)
	{
		if (IsOnFloor())
		{
			// Follow the slope, so the ground ahead is not taken for an obstacle.
			Vector3 normal = GetFloorNormal();
			motion.Y = -(normal.X * motion.X + normal.Z * motion.Z) / normal.Y;
		}

		PlaceProbe(probe, bodyHeight, motion);
		// The first value is the part of the motion that is free: 1 = nothing on the way.
		return GetWorld3D().DirectSpaceState.CastMotion(probe)[0] < 1.0f;
	}

	private void PlaceProbe(PhysicsShapeQueryParameters3D probe, float bodyHeight, Vector3 motion)
	{
		// The top of the probe is the top of the body, the gap is only at the feet.
		probe.Transform = new Transform3D(Basis.Identity, GlobalPosition + Vector3.Up * (bodyHeight + ProbeGroundGap) / 2);
		probe.Motion = motion;
	}

	private void SetCrouching(bool crouching)
	{
		if (_isCrouching == crouching) return;

		_isCrouching = crouching;
		_clearTime = 0;
		_capsule.Height = crouching ? Data.CrouchHeight : _standHeight;
		// The origin of the enemy is at the feet.
		_collision.Position = Vector3.Up * _capsule.Height / 2;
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
		// StartAttack() plays the attack clips, and it is never interrupted.
		if (_animation == null || _isAttacking) return;

		StringName next = IdleAnimation;
		float speedScale = 1.0f;
		float groundSpeed = new Vector2(Velocity.X, Velocity.Z).Length();

		if (_isCrouching)
		{
			next = CrouchAnimation;
			speedScale = Mathf.Max(groundSpeed / Data.CrouchSpeed, MinCrouchPlayback);
		}
		else if (groundSpeed > 0.1f)
		{
			next = WalkAnimation;
			speedScale = groundSpeed / Data.WalkAnimationSpeed;
		}

		_animation.SpeedScale = speedScale;

		if (_animation.CurrentAnimation != next || !_animation.IsPlaying())
		{
			bool changesHeight = next == CrouchAnimation || _animation.CurrentAnimation == CrouchAnimation;
			_animation.Play(next, changesHeight ? CrouchBlendTime : AnimationBlendTime);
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
