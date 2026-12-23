using Godot;
using System;

public partial class Enemy : CharacterBody3D
{
	[Export] public EnemyData Data;
	private float _currentHealth;
	private double _lastLogTime = 0;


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

		var players = GetTree().GetNodesInGroup("player");
		if (players.Count > 0)
		{
			GD.Print("Enemy: Player found in _Ready!");
		}
		else
		{
			GD.PushWarning("Enemy: Player NOT found in _Ready!");
		}

		// Initialize health with a safe fallback if Data is null
		_currentHealth = Data != null ? Data.MaxHealth : 100.0f;
	}

	public override void _PhysicsProcess(double delta)
	{
		if (Data == null) return;

		// Apply gravity
		if (!IsOnFloor())
		{
			Vector3 gravity = (Vector3)GetGravity() * (float)delta;
			Velocity += gravity;
		}

		// Simple AI logic
		Node3D player = null;
		float distanceToPlayer = 0;
		
		// Try to find player in "player" group first
		var players = GetTree().GetNodesInGroup("player");
		if (players.Count > 0)
		{
			player = players[0] as Node3D;
		}
		else
		{
			// Fallback to manual node name
			player = GetNodeOrNull("Player") as Node3D;
		}

		if (player != null)
		{
			distanceToPlayer = GlobalPosition.DistanceTo(player.GlobalPosition);

			if (distanceToPlayer <= Data.DetectionRange && distanceToPlayer > Data.AttackRange)
			{
				// Move towards the player
				Vector3 direction = (player.GlobalPosition - GlobalPosition).Normalized();
				Velocity = direction * Data.MoveSpeed;
			}
			else
			{
				Velocity = Vector3.Zero;
			}
		}

		// Throttled diagnostic logs (once per second)
		double currentTime = Time.GetTicksMsec() / 1000.0;
		if (currentTime > _lastLogTime + 1.0)
		{
			_lastLogTime = currentTime;
			if (player == null)
			{
				GD.PushWarning("Enemy: Player node not found during physics process");
			}
			else
			{
				GD.Print($"Enemy: Distance={distanceToPlayer:F2}, Detection={Data.DetectionRange}, Attack={Data.AttackRange}, Velocity={Velocity}");
			}
		}

		MoveAndSlide();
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
