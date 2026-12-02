#version 300 es
precision highp float;

in vec3 v_normal;
in vec3 v_surfaceToLight;
in vec3 v_surfaceToView;
// TRAFFIC: color of the vertex (from the MTL file, white if the model has none)
in vec4 v_color;
// TRAFFIC: light emitted by the surface itself (the bulb that is on)
uniform vec4 u_emissive;

// Scene uniforms (from Light3D)
uniform vec4 u_ambientLight;
uniform vec4 u_diffuseLight;
uniform vec4 u_specularLight;

// Model uniforms (material of the object)
uniform vec4 u_ambientColor;
uniform vec4 u_diffuseColor;
uniform vec4 u_specularColor;
uniform float u_shininess;

out vec4 outColor;

in vec3 v_worldPosition;
uniform vec3 u_trafficLightPosition[48];
uniform vec4 u_trafficLightColor[48];

void main() {
    // v_normal must be normalized because the GPU interpolates the
    // per-vertex value for every fragment.
    vec3 normal = normalize(v_normal);

    // Normalize the direction vectors the same way.
    vec3 surfToLightDirection = normalize(v_surfaceToLight);
    vec3 surfToViewDirection = normalize(v_surfaceToView);

    // ------------------------------------------------------------------
    // TODO 1: Ambient term
    //         The light contribution that reaches the surface no matter
    //         its orientation. Combines the material colors with the
    //         light.
    vec4 ambientColor = u_ambientLight * u_ambientColor * v_color;  // TRAFFIC: * v_color

    // TODO 2: Diffuse term (Lambert's law)
    //         The light absorbed and re-emitted by the surface, based on
    //         how directly the normal faces the light. A surface facing
    //         away from the light contributes nothing (negative values
    //         are not physical).
    float diffuseIntensity = max(dot(normal, surfToLightDirection), 0.0);
    vec4 diffuseColor = diffuseIntensity * u_diffuseLight * u_diffuseColor * v_color;  // TRAFFIC: * v_color

    // TODO 3: Reflection vector
    //         The direction in which a ray of light bouncing off this
    //         surface would leave it (see the references in README.md).
    vec3 reflectionVector = 2.0 * dot(normal, surfToLightDirection) * normal - surfToLightDirection;


    // TODO 4: Specular term (Phong reflection)
    //         The light that bounces directly toward the eye: larger
    //         when the view direction is close to the reflection
    //         direction, and sharpened by the material's shininess.
    //         Typically only meaningful when the surface faces the light.
    float specularIntensity = diffuseIntensity > 0.0 ? pow(max(dot(reflectionVector, surfToViewDirection), 0.0), u_shininess) : 0.0;
    vec4 specularColor = specularIntensity * u_specularLight * u_specularColor;


    // TODO 5: Final color
    //         The three terms above are independent contributions of the
    //         same light: combine them into the color of the fragment.
    // PLACEHOLDER: replace me (an unlit gray cube is rendered until you do)
    outColor = ambientColor + diffuseColor + specularColor;

    for (int i = 0; i < 48; i++) {
        vec3 toLight = u_trafficLightPosition[i] - v_worldPosition;
        float distancia = length(toLight);
        float intensidad = max(dot(normal, normalize(toLight)), 0.0);
        float atenuacion = 1.0 / (1.0 + 3.0 * distancia * distancia);
        outColor += intensidad * atenuacion * u_trafficLightColor[i] * u_diffuseColor * v_color;
    }

    // TRAFFIC: the bulb that is on glows with its own color
    outColor += u_emissive;
    outColor.a = 1.0;

}