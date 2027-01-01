shader_type spatial;
// Tree crowns: cards with cut-out leaves. Same light and wind as foliage.gdshader, which stays without
// a cut-out because grass is modelled leaf by leaf.
// UV: brush strokes of the atlas. UV2: leaf_cards.png. Vertex alpha says how much a point moves.
render_mode cull_disabled, diffuse_lambert_wrap, specular_disabled;

uniform sampler2D atlas : source_color, filter_linear_mipmap;
uniform sampler2D leaves : source_color, filter_linear_mipmap;
uniform float gain = 2.6;
uniform float wind = 0.1;
uniform float backlight = 0.45;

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
	vec4 leaf = texture(leaves, UV2);
	// A card seen from its edge is a thin line, so it fades out. The dense tile (cores, trunks) never does.
	vec3 side = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
	float edge = smoothstep(0.2, 0.42, abs(dot(side, VIEW)));
	float solid = step(0.5, UV2.x) * step(0.5, UV2.y);
	ALPHA = leaf.a * max(edge, solid);
	ALPHA_SCISSOR_THRESHOLD = 0.45;
	ALBEDO = texture(atlas, UV).rgb * leaf.rgb * COLOR.rgb * gain;
	ROUGHNESS = 1.0;
	BACKLIGHT = ALBEDO * backlight;
}
