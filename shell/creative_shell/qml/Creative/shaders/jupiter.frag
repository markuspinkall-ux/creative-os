#version 440
// Gibeon OS 5 „Jolly Jupiter“: Pastell-Planet als Kugel. Die abgewickelte Textur dreht sich (spin),
// Licht von oben links, fliederfarbene Nachtseite, heller Rand und ein zarter Atmosphärenschein.
// Rechnet dasselbe wie kugel()/shade() in tools/jupiter-wallpaper.py.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float spin;      // 0 … 1 = eine Umdrehung
    float tilt;      // Neigung der Bänder (Bogenmaß)
    float rim;       // Rand um die Kugel für den Schein (1.25)
    float px;        // Radius in Pixeln (für die Kantenglättung)
    vec4 light;      // Lichtrichtung xyz
};
layout(binding = 1) uniform sampler2D tex;

void main() {
    vec2 q = (qt_TexCoord0 * 2.0 - 1.0) * rim;
    float d = length(q);
    vec3 L = normalize(light.xyz);
    if (d >= 1.0) {
        float halo = exp(-(d - 1.0) * 9.0) * 0.5;
        float a = halo * clamp((d - 1.0) * px + 1.0, 0.0, 1.0);
        fragColor = vec4(vec3(0.875, 0.890, 1.0) * a, a) * qt_Opacity;
        return;
    }
    float z = sqrt(max(0.0, 1.0 - d * d));
    float c = cos(tilt), s = sin(tilt);
    vec2 r = vec2(q.x * c - q.y * s, q.x * s + q.y * c);
    float lat = asin(clamp(r.y, -1.0, 1.0));
    float lon = atan(r.x, z);
    vec2 uv = vec2(fract(spin + lon / 6.2831853 + 0.5), 0.5 + lat / 3.1415927);
    vec3 col = texture(tex, uv).rgb;
    float diff = clamp(dot(vec3(q, z), L), 0.0, 1.0);
    col *= 0.8 + 0.3 * diff;
    float night = pow(clamp(1.0 - diff * 1.6, 0.0, 1.0), 1.5);
    col = mix(col, vec3(0.612, 0.561, 0.878), night * 0.5);
    col += pow(clamp(1.0 - z, 0.0, 1.0), 3.0) * 0.35 * vec3(0.933, 0.941, 1.0);
    col += pow(diff, 24.0) * 0.12;
    col = clamp(col, 0.0, 1.0);
    // Kante glätten und den Schein dahinter weich einblenden
    float edge = clamp((1.0 - d) * px, 0.0, 1.0);
    vec3 haloCol = vec3(0.875, 0.890, 1.0);
    vec3 rgb = mix(haloCol, col, edge);
    float a = mix(0.5, 1.0, edge);
    fragColor = vec4(rgb * a, a) * qt_Opacity;
}
