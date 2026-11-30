#version 300 es
precision highp float;

in vec3 v_normal;
in vec3 v_surfaceToLight;
in vec3 v_surfaceToView;
// TRAFFIC: color of the vertex (from the MTL file, white if the model has none)
in vec4 v_color;
// TRAFFIC: world position of the surface
in vec3 v_worldPosition;

// TRAFFIC: one point light for each traffic light (green or red)
const int NUM_TRAFFIC_LIGHTS = 48;
uniform vec3 u_trafficLightPosition[NUM_TRAFFIC_LIGHTS];
uniform vec4 u_trafficLightColor[NUM_TRAFFIC_LIGHTS];
// TRAFFIC: attenuation, so each traffic light only lights its surroundings
uniform float u_constant;
uniform float u_linear;
uniform float u_quadratic;
// TRAFFIC: distance after which a traffic light does not light anymore
uniform float u_range;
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

    // TRAFFIC: diffuse term of each traffic light, with attenuation
    for (int i = 0; i < NUM_TRAFFIC_LIGHTS; i++) {
        vec3 surfToTrafficLight = u_trafficLightPosition[i] - v_worldPosition;
        float distance = length(surfToTrafficLight);
        float attenuation = 1.0 / (u_constant + u_linear * distance + u_quadratic * distance * distance);
        attenuation *= max(1.0 - distance / u_range, 0.0);
        float trafficDiffuse = max(dot(normal, normalize(surfToTrafficLight)), 0.0);
        outColor += trafficDiffuse * attenuation * u_trafficLightColor[i] * u_diffuseColor * v_color;
    }

    // TRAFFIC: the bulb that is on glows with its own color
    outColor += u_emissive;
    outColor.a = 1.0;

}
