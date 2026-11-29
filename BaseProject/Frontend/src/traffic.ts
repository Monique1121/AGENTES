/*
 * 3D visualization of the traffic simulation (Mesa server in TrafficBackend).
 *
 * Based on src/random_agents.ts (base project) and on the Phong activity
 * Graphics/11_Lighting/07_phong_activity (shaders and use of Light3D).
 *
 * Step 1: draws the city (roads, buildings, destinations and traffic lights)
 * with 3D models and Phong lighting. Cars and traffic light lights come next.
 *
 * Requires the traffic server running:
 * BaseProject/TrafficBackend/city_server.py
 */

'use strict';

import * as twgl from 'twgl-base.js';
import GUI from 'lil-gui';
import { M4, type Mat4, type Vec3 } from '../libs/3d-lib';
import { Scene } from '../libs/scene_multi_shader.js';
import { type Color } from '../libs/color.ts';
import { Object3DProgram } from '../libs/object3d_multi_shader.ts';
import { Camera3D } from '../libs/camera3d.ts';
import { Light3D } from '../libs/light3d.ts';
import { ObjLoader } from '../libs/obj_loader.ts';

// Functions for the communication with the traffic server
import { type AgentInfo, initTrafficModel, getCity,
         getTrafficLights, updateModel, getStats } from './traffic_api.ts';

// Phong shaders (based on the Phong activity, 07_phong_activity)
import vsPhongGLSL from '../assets/shaders/vs_phong_traffic.glsl?raw';
import fsPhongGLSL from '../assets/shaders/fs_phong_traffic.glsl?raw';

// 3D models (OBJ + MTL)
import cubeObj from '../assets/models/cube_normals.obj?raw';
import stoplightObj from '../assets/models/stoplight_1.obj?raw';
import stoplightMtl from '../assets/models/stoplight_1.mtl?raw';

// Rotation (radians, around Y) so the traffic light faces the cars that
// arrive in each direction. The model faces +Z. In the world, "Up" in the
// map is -Z (the rows of the map file grow towards +Z).
const LIGHT_ROTATION: Record<string, number> = {
    Right: -Math.PI / 2,
    Left: Math.PI / 2,
    Up: 0,
    Down: Math.PI,
};

// An object of the city and the template (model) it uses
interface CityObject {
    name: string;
    template: string;
    object: Object3DProgram;
}

class TrafficScene extends Scene {

    settings = {
        updateDelay: 500,      // Milliseconds between simulation steps
        paused: false,
    };


    camera: Camera3D;
    width: number = 0;
    height: number = 0;
    elapsed: number = 0;
    updating: boolean = false;
    running: boolean = true;

    city: CityObject[] = [];
    trafficLights = new Map<string, AgentInfo>();
    statsElement: HTMLElement | null = document.getElementById('stats');

    constructor(gl: WebGL2RenderingContext) {
        super(gl, {
            phong: { vs: vsPhongGLSL, fs: fsPhongGLSL },
        });

        // Camera looking at the city from above; the target is set in setupCity
        this.camera = new Camera3D(0, 45, 0, 0.9, [0, 0, 10], [0, 0, 0]);
        this.camera.setupControls();

        // The sun: a light high above the city (stored with Scene.addLight)
        this.addLight('sun', new Light3D(
            0,                      // ID
            [10, 40, 5],            // Position
            [0.4, 0.4, 0.4, 1.0],   // Ambient
            [0.9, 0.9, 0.85, 1.0],  // Diffuse
            [0.3, 0.3, 0.3, 1.0],   // Specular
        ));

        // Templates: geometry loaded once and duplicated for every agent
        // The cube has no MTL file, so its vertices are white and the color
        // comes only from the object (u_diffuseColor)
        const cube = new ObjLoader().loadObj(cubeObj);
        cube.a_color.data = cube.a_color.data.map(() => 1);
        this.addObject('road', 'phong', cube, [0.25, 0.25, 0.27, 1]);
        this.addObject('building', 'phong', cube, [0.6, 0.6, 0.65, 1]);
        this.addObject('destination', 'phong', cube, [0.2, 0.5, 0.9, 1]);

        // The traffic light uses the colors of its MTL file (object color white)
        const stoplightLoader = new ObjLoader();
        stoplightLoader.loadMtl(stoplightMtl);
        this.addObject('stoplight', 'phong', stoplightLoader.loadObj(stoplightObj), [1, 1, 1, 1]);
    }

    /*
     * Converts a cell of the grid (x, z from the server) into world coordinates.
     * The z axis is flipped so the city looks like the map file.
     */
    toWorld(agent: AgentInfo): [number, number] {
        return [agent.x, this.height - 1 - agent.z];
    }

    /*
     * Creates a copy of a template for an agent of the city.
     */
    addCityObject(template: string, agent: AgentInfo, color?: Color): Object3DProgram {
        const name = `${template}_${agent.id}`;
        const object = this.duplicateObject(name, template, color);
        // clone() does not copy the shininess, so it is set here
        object.shininess = 30;
        this.city.push({ name, template, object });
        return object;
    }

    /*
     * Creates the 3D objects for all the static agents of the city.
     */
    setupCity(width: number, height: number, roads: AgentInfo[], obstacles: AgentInfo[],
              trafficLights: AgentInfo[], destinations: AgentInfo[]): void {
        this.width = width;
        this.height = height;
        this.camera.target = { x: width / 2, y: 0, z: height / 2 };

        // Roads: flat dark tiles. Traffic light cells are also roads.
        for (const road of [...roads, ...trafficLights]) {
            const [x, z] = this.toWorld(road);
            const tile = this.addCityObject('road', { ...road, id: `r${road.id}` });
            tile.transforms.t = { x, y: -0.05, z };
            tile.transforms.s = { x: 0.5, y: 0.05, z: 0.5 };
        }

        // Buildings: boxes with different heights and shades
        for (const obstacle of obstacles) {
            const [x, z] = this.toWorld(obstacle);
            // Pseudo-random height that does not change between runs
            const h = 0.6 + ((Number(obstacle.id) * 37) % 100) / 100 * 2.0;
            const shade = 0.45 + ((Number(obstacle.id) * 53) % 30) / 100;
            const building = this.addCityObject('building', obstacle, [shade, shade, shade + 0.05, 1]);
            building.transforms.t = { x, y: h / 2, z };
            building.transforms.s = { x: 0.45, y: h / 2, z: 0.45 };
        }

        // Destinations: blue platforms
        for (const destination of destinations) {
            const [x, z] = this.toWorld(destination);
            const pad = this.addCityObject('destination', destination);
            pad.transforms.t = { x, y: 0.05, z };
            pad.transforms.s = { x: 0.45, y: 0.05, z: 0.45 };
        }

        // Traffic lights: OBJ model rotated towards the incoming cars
        for (const light of trafficLights) {
            const [x, z] = this.toWorld(light);
            const stoplight = this.addCityObject('stoplight', light);
            stoplight.transforms.t = { x, y: 0, z };
            stoplight.transforms.s = { x: 0.5, y: 0.5, z: 0.5 };
            stoplight.transforms.rr.y = LIGHT_ROTATION[light.direction ?? 'Up'];
            this.trafficLights.set(light.id, light);
        }
    }

    /*
     * Builds the world matrix of an object with transformation matrices:
     * World = T * Rz * Ry * Rx * S
     */
    worldMatrix(object: Object3DProgram): Mat4 {
        const v3_tra: Vec3 = object.posArray;
        const v3_sca: Vec3 = object.scaArray;

        let transforms: Mat4 = M4.identity();
        transforms = M4.multiply(M4.scale(v3_sca), transforms);
        transforms = M4.multiply(M4.rotationX(object.transforms.rr.x), transforms);
        transforms = M4.multiply(M4.rotationY(object.transforms.rr.y), transforms);
        transforms = M4.multiply(M4.rotationZ(object.transforms.rr.z), transforms);
        transforms = M4.multiply(M4.translation(v3_tra), transforms);
        return transforms;
    }

    /*
     * Sets the uniforms of an object and draws it.
     */
    prepareObject(cityObject: CityObject, viewProjectionMatrix: Mat4): void {
        const { object } = cityObject;
        const world = this.worldMatrix(object);

        const uniforms = {
            u_world: world,
            u_worldViewProjection: M4.multiply(viewProjectionMatrix, world),
            u_worldInverseTransform: M4.transpose(M4.inverse(world)),
            u_ambientColor: object.color,
            u_diffuseColor: object.color,
            u_specularColor: object.color,
            u_shininess: object.shininess,
        };

        this.drawObject(cityObject.name, uniforms);
    }

    // Function to do the actual display of the scene
    async render(deltaTime: number): Promise<void> {
        const { gl } = this;

        gl.clearColor(0.55, 0.7, 0.85, 1);
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        gl.enable(gl.CULL_FACE);
        gl.enable(gl.DEPTH_TEST);

        // Check for camera keys and update the camera position
        this.camera.checkKeys();
        const viewProjectionMatrix = this.camera.setupViewProjection(gl);

        // Scene uniforms, shared by every object (as in the Phong activity)
        const globalUniforms = {
            u_ambientLight: this.getLight('sun').ambient,
            u_diffuseLight: this.getLight('sun').diffuse,
            u_specularLight: this.getLight('sun').specular,
            u_lightWorldPosition: this.getLight('sun').posArray,
            u_viewWorldPosition: this.camera.posArray,
        };
        for (const [_name, program] of this.programs) {
            gl.useProgram(program.program);
            twgl.setUniforms(program, globalUniforms);
        }

        for (const cityObject of this.city) {
            this.prepareObject(cityObject, viewProjectionMatrix);
        }

        // Advance the simulation after the elapsed time
        this.elapsed += deltaTime;
        if (this.elapsed >= this.settings.updateDelay && !this.updating
            && !this.settings.paused && this.running) {
            this.elapsed = 0;
            this.updating = true;
            this.step().finally(() => { this.updating = false; });
        }
    }

    /*
     * Advances the simulation one step and reads the new state.
     */
    async step(): Promise<void> {
        try {
            this.running = await updateModel();
            for (const light of await getTrafficLights()) {
                this.trafficLights.set(light.id, light);
            }
            const stats = await getStats();
            if (this.statsElement) {
                this.statsElement.textContent =
                    `Step ${stats.step} · Autos: ${stats.cars} · Creados: ${stats.spawned}` +
                    ` · Llegaron: ${stats.arrived}` + (stats.running ? '' : ' · Simulación terminada');
            }
        } catch (error) {
            console.log(error);
        }
    }

    // Setup UI controls
    setupUI() {
        const gui = new GUI();

        const simFolder = gui.addFolder('Simulación:');
        simFolder.add(this.settings, 'updateDelay', 50, 2000).name('ms por step');
        simFolder.add(this.settings, 'paused').name('Pausa');

        const lightFolder = gui.addFolder('Iluminación:');
        lightFolder.addColor(this.getLight('sun'), 'ambient').name('Ambiente');
        lightFolder.addColor(this.getLight('sun'), 'diffuse').name('Sol');
        lightFolder.add(this.getLight('sun').position, 'x', -50, 50).name('Sol x');
        lightFolder.add(this.getLight('sun').position, 'y', 1, 80).name('Sol y');
        lightFolder.add(this.getLight('sun').position, 'z', -50, 50).name('Sol z');
        lightFolder.close();
    }
}

/*
 * Main function to initialize the WebGL context, create the scene, and set up the UI.
 */
async function main(): Promise<number> {
    const canvas = document.querySelector('canvas');
    if (!canvas) {
        throw new Error('No canvas element found in the document');
    }

    const gl = canvas.getContext('webgl2');
    if (!gl) {
        throw new Error('WebGL2 is not supported by this browser');
    }

    const scene = new TrafficScene(gl);

    // Initialize the traffic model and read the city
    const { width, height } = await initTrafficModel();
    const city = await getCity();
    scene.setupCity(width, height, city.roads, city.obstacles,
                    city.trafficLights, city.destinations);

    scene.setupUI();
    scene.draw(0);

    return 0;
}

main()
