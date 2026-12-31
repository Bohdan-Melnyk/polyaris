shader_type spatial;
// Leaves and grass: brush strokes from the atlas, soft light from both sides, light wind.
// Vertex alpha says how much a point moves.
render_mode cull_disabled, diffuse_lambert_wrap, specular_disabled;

uniform sampler2D atlas : source_color, filter_linear_mipmap;
uniform bool use_atlas = true;
uniform float gain = 1.7;
uniform float wind = 0.12;
uniform float backlight = 0.35;

void vertex() {
	vec3 origin = MODEL_MATRIX[3].xyz;
	vec3 world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float phase = dot(origin.xz, vec2(0.11, 0.07)) + dot(world, vec3(0.35, 0.2, 0.3));
	float push = sin(TIME * 1.3 + phase) + 0.4 * sin(TIME * 3.7 + phase * 2.3);
	VERTEX.xz += vec2(0.8, 0.5) * push * wind * COLOR.a;
}

void fragment() {
	// Godot turns the normal of back faces; leaves should be lit as one soft volume instead.
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
	vec3 base = use_atlas ? texture(atlas, UV).rgb : vec3(1.0);
	ALBEDO = base * COLOR.rgb * gain;
	ROUGHNESS = 1.0;
	BACKLIGHT = ALBEDO * backlight;
}
