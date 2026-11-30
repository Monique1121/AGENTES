#version 300 es
in vec4 a_position;
in vec3 a_normal;
// TRAFFIC: color of each vertex (read from the MTL file of the model)
in vec4 a_color;

// Scene uniforms
uniform vec3 u_lightWorldPosition;
uniform vec3 u_viewWorldPosition;

// Model uniforms
uniform mat4 u_world;
uniform mat4 u_worldInverseTransform;
uniform mat4 u_worldViewProjection;

out vec3 v_normal;
out vec3 v_surfaceToLight;
out vec3 v_surfaceToView;
// TRAFFIC: send the vertex color to the fragment shader
out vec4 v_color;
// TRAFFIC: position of the surface in the world (for the traffic light lights)
out vec3 v_worldPosition;

void main() {
    // Transform the position of the vertices
    gl_Position = u_worldViewProjection * a_position;

    // TODO 1: Send the normal transformed by the object's own
    //         transformations (rotation, scale, ...). The untransformed
    //         normal below is only a placeholder so the page still renders.
    v_normal = mat3(u_worldInverseTransform) * a_normal;  // PLACEHOLDER: replace me

    // TODO 2: Send the direction pointing from this point of the
    //         surface toward the light.
    vec3 surfaceWorldPosition = (u_world * a_position).xyz;

    // TODO 3: Send the direction pointing from this point of the
    //         surface toward the view (camera).
    v_surfaceToLight = u_lightWorldPosition - surfaceWorldPosition;  // PLACEHOLDER: replace me
    v_surfaceToView = u_viewWorldPosition - surfaceWorldPosition;    // PLACEHOLDER: replace me

    // TRAFFIC: pass the color of the vertex
    v_color = a_color;

    // TRAFFIC: send the world position of the surface
    v_worldPosition = surfaceWorldPosition;
}
