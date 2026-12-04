/*
 * 3D visualization of the traffic simulation (Mesa server in TrafficBackend).
 *
 * Based on src/random_agents.ts (base project) and on the Phong activity
 * Graphics/11_Lighting/07_phong_activity (shaders and use of Light3D).
 *
 * Step 1: draws the city (roads, buildings, destinations and traffic lights)
 * with 3D models and Phong lighting.
 * Step 2: cars and their wheels, moved with transformation matrices.
 * Step 3: the bulb of every traffic light glows green or red.
 * 
 * Added: trucks with 3 fixed routes (one color each), road markings,
 * OBJ models for buildings and cars, and a day/night cycle.
 *  Parts of this file were made with AI assistance (Claude); see the
 * "Registro de uso de IA" document. The main ones are marked with "Hecho con apoyo de IA".
 * 
 * Requires the traffic server running:
 * BaseProject/TrafficBackend/city_server.py
 */

'use strict';

import * as twgl from 'twgl-base.js';
import GUI from 'lil-gui';
import { M4, V3, type Mat4, type Vec3 } from '../libs/3d-lib';
import { Scene } from '../libs/scene_multi_shader.js';
import { type Color } from '../libs/color.ts';
import { Object3DProgram } from '../libs/object3d_multi_shader.ts';
import { Camera3D } from '../libs/camera3d.ts';
import { Light3D } from '../libs/light3d.ts';
import { ObjLoader } from '../libs/obj_loader.ts';

// Función para cargar los datos de la ciudad y de los agentes desde el servidor
import { type AgentInfo, initTrafficModel, getCity,
         getTrafficLights, getCars, getTrucks, updateModel, getStats } from './traffic_api.ts';

// Phong shaders (vertex and fragment) for the 3D models of the city and the agents
import vsPhongGLSL from '../assets/shaders/vs_phong_traffic.glsl?raw';
import fsPhongGLSL from '../assets/shaders/fs_phong_traffic.glsl?raw';

// 3D models (OBJ + MTL)
import cubeObj from '../assets/models/cube_normals.obj?raw';
import stoplightObj from '../assets/models/stoplight_1.obj?raw';
import stoplightMtl from '../assets/models/stoplight_1.mtl?raw';
// Truck: Free Low Poly Vehicles Pack by Rgsdev (CC0), converted to OBJ
import truckObj from '../assets/models/truck.obj?raw';
import truckMtl from '../assets/models/truck.mtl?raw';
import truckWheelObj from '../assets/models/truck_wheel.obj?raw';
import truckWheelMtl from '../assets/models/truck_wheel.mtl?raw';
import sphereObj from '../assets/models/sphere_flat.obj?raw';

// Edificios y carros convertidos a OBJ con colores planos (ver CREDITOS.txt):
// KayKit City Builder Bits y Car Kit de Kay Lousberg (CC0), Lowpoly Urban Building
// de AspectStudios, PSX Japanese Apartment de DeadFrame Studio y OXXO de jomalon (CC BY 4.0)
import edificioLadrilloObj from '../assets/models/edificio_ladrillo.obj?raw';
import edificioLadrilloMtl from '../assets/models/edificio_ladrillo.mtl?raw';
import edificioJaponesObj from '../assets/models/edificio_japones.obj?raw';
import edificioJaponesMtl from '../assets/models/edificio_japones.mtl?raw';
import oxxoObj from '../assets/models/oxxo.obj?raw';
import oxxoMtl from '../assets/models/oxxo.mtl?raw';
import kaykitAObj from '../assets/models/kaykit_a.obj?raw';
import kaykitAMtl from '../assets/models/kaykit_a.mtl?raw';
import kaykitBObj from '../assets/models/kaykit_b.obj?raw';
import kaykitBMtl from '../assets/models/kaykit_b.mtl?raw';
import kaykitCObj from '../assets/models/kaykit_c.obj?raw';
import kaykitCMtl from '../assets/models/kaykit_c.mtl?raw';
import kaykitDObj from '../assets/models/kaykit_d.obj?raw';
import kaykitDMtl from '../assets/models/kaykit_d.mtl?raw';
import kaykitEObj from '../assets/models/kaykit_e.obj?raw';
import kaykitEMtl from '../assets/models/kaykit_e.mtl?raw';
import kaykitFObj from '../assets/models/kaykit_f.obj?raw';
import kaykitFMtl from '../assets/models/kaykit_f.mtl?raw';
import kaykitGObj from '../assets/models/kaykit_g.obj?raw';
import kaykitGMtl from '../assets/models/kaykit_g.mtl?raw';
import kaykitHObj from '../assets/models/kaykit_h.obj?raw';
import kaykitHMtl from '../assets/models/kaykit_h.mtl?raw';
// Carros (5 modelos) y su llanta, de KayKit
import carroSedanObj from '../assets/models/carro_sedan.obj?raw';
import carroSedanMtl from '../assets/models/carro_sedan.mtl?raw';
import carroTaxiObj from '../assets/models/carro_taxi.obj?raw';
import carroTaxiMtl from '../assets/models/carro_taxi.mtl?raw';
import carroPoliceObj from '../assets/models/carro_police.obj?raw';
import carroPoliceMtl from '../assets/models/carro_police.mtl?raw';
import carroHatchbackObj from '../assets/models/carro_hatchback.obj?raw';
import carroHatchbackMtl from '../assets/models/carro_hatchback.mtl?raw';
import carroStationwagonObj from '../assets/models/carro_stationwagon.obj?raw';
import carroStationwagonMtl from '../assets/models/carro_stationwagon.mtl?raw';
import llantaKaykitObj from '../assets/models/llanta_kaykit.obj?raw';
import llantaKaykitMtl from '../assets/models/llanta_kaykit.mtl?raw';

// Rotation (radians, around Y) so the traffic light faces the cars that
// arrive in each direction. The model faces +Z. In the world, "Up" in the
// map is -Z (the rows of the map file grow towards +Z).
const LIGHT_ROTATION: Record<string, number> = {
    Right: -Math.PI / 2,
    Left: Math.PI / 2,
    Up: 0,
    Down: Math.PI,
};

// ---------------------------------------------------------------- cars
// Rotation (radians, around Y) of the car for each direction. The car model
// is longer along X and its front points to +X. Ry(a) sends +X to
// (cos a, 0, -sin a), so "Up" (world -Z) is +90 degrees.
const CAR_ANGLE: Record<string, number> = {
    Right: 0,
    Left: Math.PI,
    Up: Math.PI / 2,
    Down: -Math.PI / 2,
};


// How each kind of vehicle is drawn: its model, its size and its wheels
interface VehicleType {
    template: string;                          // Model of the body
    wheel: string;                             // Model of the wheels
    scale: number;                             // Size of the body
    wheelOffsets: [number, number, number][];  // Position of each wheel (model units)
    wheelSize: [number, number, number];       // Size of the wheel model
}

// Carro: escala 0.85 para que mida casi una celda.
// Las 4 llantas: adelante (x = 0.25) y atrás (x = -0.26), a cada lado (z = ±0.18)
const CAR_TYPE: VehicleType = {
    template: 'car', wheel: 'llanta_kaykit', scale: 0.85,
    wheelOffsets: [
        [ 0.25, 0.072, -0.18], [ 0.25, 0.072, 0.18],
        [-0.26, 0.072, -0.18], [-0.26, 0.072, 0.18],
    ],
    wheelSize: [1, 1, 1],
};

// Modelos de carro: cada carro toma uno según su id
const CAR_MODELS = ['carro_sedan', 'carro_taxi', 'carro_police', 'carro_hatchback', 'carro_stationwagon'];

// ------------------------------------------------------- día y noche
// Momentos del día. Entre uno y otro los colores se van mezclando poco a poco.
//   cielo:    color del fondo
//   ambiente: luz ambiental (azul oscuro de noche)
//   sol:      luz del sol (negro de noche porque no hay sol)

// Hecho con apoyo de IA: Ciclos de dia/noche para la simulación
const MOMENTOS_DIA = [
    { hora: 0,  cielo: [0.0, 0.0, 0.1], ambiente: [0.1, 0.1, 0.2], sol: [0.0, 0.0, 0.0] },  // noche
    { hora: 5,  cielo: [0.0, 0.0, 0.1], ambiente: [0.1, 0.1, 0.2], sol: [0.0, 0.0, 0.0] },  // noche
    { hora: 7,  cielo: [0.9, 0.5, 0.3], ambiente: [0.3, 0.2, 0.2], sol: [0.9, 0.5, 0.3] },  // amanecer
    { hora: 9,  cielo: [0.5, 0.7, 0.9], ambiente: [0.4, 0.4, 0.4], sol: [0.9, 0.9, 0.9] },  // día
    { hora: 16, cielo: [0.5, 0.7, 0.9], ambiente: [0.4, 0.4, 0.4], sol: [0.9, 0.9, 0.9] },  // día
    { hora: 18, cielo: [0.9, 0.4, 0.2], ambiente: [0.3, 0.2, 0.2], sol: [0.9, 0.4, 0.2] },  // atardecer
    { hora: 20, cielo: [0.0, 0.0, 0.1], ambiente: [0.1, 0.1, 0.2], sol: [0.0, 0.0, 0.0] },  // noche
    { hora: 24, cielo: [0.0, 0.0, 0.1], ambiente: [0.1, 0.1, 0.2], sol: [0.0, 0.0, 0.0] },  // noche (igual que la hora 0)
];

// Mezcla dos colores: con t = 0 da el color a, con t = 1 da el color b
function mezclar(a: number[], b: number[], t: number): Color {
    return [
        a[0] + (b[0] - a[0]) * t,
        a[1] + (b[1] - a[1]) * t,
        a[2] + (b[2] - a[2]) * t,
        1.0,
    ];
}

// Hecho con apoyo de IA: Colores por ruta y llantas del camión
// The truck route colors are used to tint the truck model, so each route is visually distinct.
const ROUTE_COLORS = [
    'Kd 1.0 0.85 0.0',     // 0: horizontal (yellow)
    'Kd 0.0 0.351 0.1666',  // 1: vertical (green, the original)
    'Kd 0.05 0.25 0.85',    // 2: mix (blue)
];

// The truck model measures 5.4 units long; scaled to ~1 cell. It has 6 wheels.
const TRUCK_TYPE: VehicleType = {
    template: 'truck', wheel: 'truck_wheel', scale: 0.18,
    wheelOffsets: [
        [ 1.807, 0.4, -1.238], [-1.007, 0.4, -1.238], [-2.147, 0.4, -1.238],
        [ 1.807, 0.4,  1.238], [-1.007, 0.4,  1.238], [-2.147, 0.4,  1.238],
    ],
    wheelSize: [0.411, 0.411, 0.411],
};

// A vehicle in the scene: its body, its wheels (4 or 6) and the data to animate it
interface Car3D {
    body: string;                 // Name of the body object in the scene
    wheels: string[];             // Names of the wheel objects
    from: [number, number];       // Position (x, z) at the previous step
    to: [number, number];         // Position (x, z) at the current step
    current: [number, number];    // Interpolated position drawn this frame
    type: VehicleType;            // Car or truck (model, size and wheels)
    angleFrom: number;            // Rotation at the previous step
    angleTo: number;              // Rotation at the current step
    angle: number;                // Rotation drawn this frame
}

// ------------------------------------------------------- traffic lights
// Center of the green and red bulbs in the coordinates of the stoplight model
// (slightly in front of the lamp so the glowing sphere is visible)
const GREEN_BULB: [number, number, number] = [ 0.092, 1.987, 0.07];
const RED_BULB: [number, number, number] = [-0.148, 1.987, 0.07];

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
        route0 : 1,
        route1 : 1,
        route2 : 1,
        hour : 9,
        dayCycle : true,
        hoursPerSecond : 1,
    };


    camera: Camera3D;
    width: number = 0;
    height: number = 0;
    elapsed: number = 0;
    skyColor: number[] = [0.55, 0.70, 0.85, 1.0];
    updating: boolean = false;
    running: boolean = true;
    pedirReinicio: boolean = false;   // El botón Reiniciar lo pone en true

    city: CityObject[] = [];
    cars = new Map<string, Car3D>();
    trucks = new Map<string, Car3D>();
    sinceUpdate: number = 0;     // Milliseconds since the cars got new positions
    lastUpdate: number = 0;       // Momento (ms) en que llegaron las ultimas posiciones
    animDuration: number = 500;     // Cuanto tardan los carros en llegar a su siguiente celda
    trafficLights = new Map<string, AgentInfo>();
    stoplights = new Map<string, Object3DProgram>();   // 3D model of each traffic light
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
        // Pintura de la calle: el mismo cubo, aplastado, en blanco y en amarillo
        this.addObject('linea_blanca', 'phong', cube, [0.9, 0.9, 0.9, 1]);
        this.addObject('linea_amarilla', 'phong', cube, [0.95, 0.75, 0.1, 1]);
        // The traffic light uses the colors of its MTL file (object color white)
        const stoplightLoader = new ObjLoader();
        stoplightLoader.loadMtl(stoplightMtl);
        this.addObject('stoplight', 'phong', stoplightLoader.loadObj(stoplightObj), [1, 1, 1, 1]);

        // Small sphere that glows over the bulb that is on
        const sphere = new ObjLoader().loadObj(sphereObj);
        sphere.a_color.data = sphere.a_color.data.map(() => 1);
        this.addObject('bulb', 'phong', sphere, [0, 0, 0, 1]);  // Black: only its glow is seen

        // The trucks use the colors of their MTL file (object color white)
        // One truck template per route, each one with a different body color
        // Hecho con apoyo de IA: se generó un bucle para crear los 3 templates del camión, cada uno con un color distinto según la ruta
        for (let r = 0; r < ROUTE_COLORS.length; r++) {
            const mtl = truckMtl.replace('Kd 0.0 0.351 0.1666', ROUTE_COLORS[r]);
            const truckLoader = new ObjLoader();
            truckLoader.loadMtl(mtl);
            this.addObject(`truck_${r}`, 'phong', truckLoader.loadObj(truckObj), [1, 1, 1, 1]);
        }
        const truckWheelLoader = new ObjLoader();
        truckWheelLoader.loadMtl(truckWheelMtl);
        this.addObject('truck_wheel', 'phong', truckWheelLoader.loadObj(truckWheelObj), [1, 1, 1, 1]);

        // Edificios: cada modelo se carga una vez y luego se duplica en setupCity
        const edificios = [
            ['edificio_ladrillo', edificioLadrilloObj, edificioLadrilloMtl],
            ['edificio_japones', edificioJaponesObj, edificioJaponesMtl],
            ['oxxo', oxxoObj, oxxoMtl],
            ['kaykit_a', kaykitAObj, kaykitAMtl],
            ['kaykit_b', kaykitBObj, kaykitBMtl],
            ['kaykit_c', kaykitCObj, kaykitCMtl],
            ['kaykit_d', kaykitDObj, kaykitDMtl],
            ['kaykit_e', kaykitEObj, kaykitEMtl],
            ['kaykit_f', kaykitFObj, kaykitFMtl],
            ['kaykit_g', kaykitGObj, kaykitGMtl],
            ['kaykit_h', kaykitHObj, kaykitHMtl],
            ['carro_sedan', carroSedanObj, carroSedanMtl],
            ['carro_taxi', carroTaxiObj, carroTaxiMtl],
            ['carro_police', carroPoliceObj, carroPoliceMtl],
            ['carro_hatchback', carroHatchbackObj, carroHatchbackMtl],
            ['carro_stationwagon', carroStationwagonObj, carroStationwagonMtl],
            ['llanta_kaykit', llantaKaykitObj, llantaKaykitMtl],
        ];
        for (const [nombre, obj, mtl] of edificios) {
            const loader = new ObjLoader();
            loader.loadMtl(mtl);
            this.addObject(nombre, 'phong', loader.loadObj(obj), [1, 1, 1, 1]);
        }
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
     * Dibuja una marca de pintura en el piso: el cubo aplastado casi a 0 de alto.
     * sx y sz son la mitad del largo en x y en z (el cubo mide 2 de lado).
     */
    pintar(nombre: string, template: string, x: number, z: number, sx: number, sz: number): void {
        const marca = this.duplicateObject(nombre, template);
        marca.shininess = 30;
        marca.transforms.t = { x, y: 0.005, z };
        marca.transforms.s = { x: sx, y: 0.005, z: sz };
        this.city.push({ name: nombre, template, object: marca });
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

        // ---- Pintura de la calle ----
        // Hecho con apoyo de IA: se generó un bucle para pintar las líneas entre carriles y las cebras en los semáforos
        // Guardamos la dirección de cada celda de calle para poder revisar a sus vecinas
        const direcciones = new Map<string, string>();
        for (const road of [...roads, ...trafficLights]) {
            if (road.direction !== undefined) {
                direcciones.set(`${road.x},${road.z}`, road.direction);
            }
        }

        // Líneas entre carriles: si la vecina va en el mismo sentido, línea blanca punteada;
        // si va en sentido contrario, línea amarilla continua.
        for (const road of roads) {
            const [x, z] = this.toWorld(road);
            const dir = road.direction;

            if (dir == 'Left' || dir == 'Right') {
                // Calle horizontal: la vecina es la de abajo en el mapa (en el mundo queda en z + 1)
                const vecina = direcciones.get(`${road.x},${road.z - 1}`);
                if (vecina == dir && road.x % 2 == 0) {
                    this.pintar(`linea_${road.id}`, 'linea_blanca', x, z + 0.5, 0.25, 0.03);
                } else if ((vecina == 'Left' || vecina == 'Right') && vecina != dir) {
                    this.pintar(`linea_${road.id}`, 'linea_amarilla', x, z + 0.5, 0.5, 0.03);
                }
            } else {
                // Calle vertical: la vecina es la de la derecha (x + 1)
                const vecina = direcciones.get(`${road.x + 1},${road.z}`);
                if (vecina == dir && road.z % 2 == 0) {
                    this.pintar(`linea_${road.id}`, 'linea_blanca', x + 0.5, z, 0.03, 0.25);
                } else if ((vecina == 'Up' || vecina == 'Down') && vecina != dir) {
                    this.pintar(`linea_${road.id}`, 'linea_amarilla', x + 0.5, z, 0.03, 0.5);
                }
            }
        }

        // Cebras: en cada semáforo, 3 franjas blancas en el sentido en que van los carros
        for (const light of trafficLights) {
            const [x, z] = this.toWorld(light);
            for (let i = -1; i <= 1; i++) {
                const nombre = `cebra_${light.id}_${i}`;
                if (light.direction == 'Left' || light.direction == 'Right') {
                    this.pintar(nombre, 'linea_blanca', x, z + i * 0.3, 0.3, 0.07);
                } else {
                    this.pintar(nombre, 'linea_blanca', x + i * 0.3, z, 0.07, 0.3);
                }
            }
        }

        // Hecho con apoyo de IA: Edificios con relleno, OXXO y MegaKit, con altura aleatoria según el id del obstáculo
        // Edificios: según el id del obstáculo se escoge el modelo.
        // Así la ciudad se ve variada pero sale igual cada vez.
        const RELLENO = ['kaykit_a', 'kaykit_b', 'kaykit_c', 'kaykit_d', 'kaykit_e',
                         'kaykit_f', 'kaykit_g', 'kaykit_h', 'edificio_ladrillo', 'edificio_japones'];
        for (const obstacle of obstacles) {
            const [x, z] = this.toWorld(obstacle);
            const n = Number(obstacle.id);

            // Todos los obstáculos tienen modelo:
            //   1 de cada 20 → edificio grande del MegaKit
            //   1 de cada 47 → OXXO
            //   el resto     → ladrillo o japonés (se alternan)
            let modelo = '';
            if (n % 47 == 0) {
                modelo = 'oxxo';
            } else {
                modelo = RELLENO[n % RELLENO.length];
            }

            // Altura distinta para cada edificio (entre 0.8 y 1.6), como hacíamos con los cubos
            const alto = 0.8 + ((n * 37) % 100) / 100 * 0.8;
            const edificio = this.addCityObject(modelo, obstacle);
            edificio.transforms.t = { x, y: 0, z };
            edificio.transforms.s = { x: 0.95, y: 0.95 * alto, z: 0.95 };
            edificio.transforms.rr.y = (n % 4) * Math.PI / 2;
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
            if (light.direction !== undefined) {
                stoplight.transforms.rr.y = LIGHT_ROTATION[light.direction];
            }
            this.trafficLights.set(light.id, light);
            this.stoplights.set(light.id, stoplight);
            this.duplicateObject(`bulb_${light.id}`, 'bulb');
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
        const world = this.worldMatrix(cityObject.object);
        this.drawWithMatrix(cityObject.name, world, viewProjectionMatrix);
    }

    /*
     * Draws the object with the given name using an already built world matrix.
     */
    drawWithMatrix(name: string, world: Mat4, viewProjectionMatrix: Mat4,
                   emissive: number[] = [0, 0, 0, 0]): void {
        const object = this.getObject(name);

        const uniforms = {
            u_world: world,
            u_worldViewProjection: M4.multiply(viewProjectionMatrix, world),
            u_worldInverseTransform: M4.transpose(M4.inverse(world)),
            u_ambientColor: object.color,
            u_diffuseColor: object.color,
            u_specularColor: object.color,
            u_shininess: object.shininess,
            u_emissive: emissive,
        };

        this.drawObject(name, uniforms);
    }

    /*
     * Position and color of the light of each traffic light, for the shader.
     * Green if the traffic light is green, red if it is red.
     */
    trafficLightUniforms() {
        const positions: number[] = [];
        const colors: number[] = [];
        for (const [id, light] of this.trafficLights) {
            const stoplight = this.stoplights.get(id);
            if (stoplight === undefined) {
                continue;
            }
            positions.push(stoplight.transforms.t.x, 1.0, stoplight.transforms.t.z);
            if (light.state) {
                colors.push(0.0, 1.0, 0.2, 1.0);      // Green
            } else {
                colors.push(1.0, 0.0, 0.0, 1.0);      // Red
            }
        }
        return {
            u_trafficLightPosition: positions,
            u_trafficLightColor: colors,
        };
    }

    /*
     * Draws the bulb that is on over each traffic light. It is a child of the
     * stoplight model:  Bulb = Stoplight * T(bulb position) * S(size)
     */
    renderBulbs(viewProjectionMatrix: Mat4): void {
        for (const [id, light] of this.trafficLights) {
            const stoplight = this.stoplights.get(id);
            if (stoplight === undefined) {
                continue;
            }
            const stoplightMatrix = this.worldMatrix(stoplight);
            const bulb = light.state ? GREEN_BULB : RED_BULB;
            let bulbMatrix: Mat4 = M4.scale(V3.create(0.08, 0.08, 0.08));
            bulbMatrix = M4.multiply(M4.translation(V3.create(...bulb)), bulbMatrix);
            bulbMatrix = M4.multiply(stoplightMatrix, bulbMatrix);
            const glow = light.state ? [0.1, 1.0, 0.3, 1] : [1.0, 0.1, 0.1, 1];
            this.drawWithMatrix(`bulb_${id}`, bulbMatrix, viewProjectionMatrix, glow);
        }
    }

    /*
     * Receives the new positions of the cars from the server.
     * New cars get a body and (4 or 6) wheels; cars that arrived are removed.
     */
    updateCars(carsInfo: AgentInfo[], vehicles: Map<string, Car3D> = this.cars,
               type: VehicleType = CAR_TYPE): void {
        const seen = new Set<string>();

        for (const info of carsInfo) {
            seen.add(info.id);
            const [x, z] = this.toWorld(info);
            // Si el servidor no manda dirección, se usa 'Right'
            let direccion = 'Right';
            if (info.direction !== undefined) {
                direccion = info.direction;
            }
            const angle = CAR_ANGLE[direccion];
            const car = vehicles.get(info.id);

            if (car === undefined) {
                // New car: duplicate the car and wheel templates
                // Trucks use the template of their route; cars use their own
                let template = type.template;
                if (info.route !== undefined) {
                    template = `truck_${info.route}`;
                } else if (type == CAR_TYPE) {
                    template = CAR_MODELS[Number(info.id) % CAR_MODELS.length];
                }
                const body = `${type.template}_${info.id}`;
                this.duplicateObject(body, template).shininess = 60;
                const wheels = type.wheelOffsets.map((_offset, i) => {
                    const name = `wheel_${type.template}_${info.id}_${i}`;
                    this.duplicateObject(name, type.wheel).shininess = 10;
                    return name;
                });
                vehicles.set(info.id, {
                    body, wheels, type,
                    from: [x, z], to: [x, z], current: [x, z],
                    angleFrom: angle, angleTo: angle, angle: angle, 
                });
            } else {
                // Existing car: it goes from where it is drawn now to the new cell
                car.from = car.current;
                car.to = [x, z];
                // Cuánto se movió en x y en z en este step
                let target = angle;
                const dx = x - car.from[0];
                const dz = z - car.from[1];

                // Si se movió de lado (cambio de carril), se inclina 45 grados hacia el carril nuevo.
                // "lado" es positivo si se movió a su izquierda y negativo si fue a su derecha.
                // (En el mundo, "Up" es hacia -z, por eso los signos)
                let lado = 0;
                if (direccion == 'Right') {
                    lado = -dz;
                } else if (direccion == 'Left') {
                    lado = dz;
                } else if (direccion == 'Up') {
                    lado = -dx;
                } else {
                    lado = dx;
                }
                if (lado > 0.5) {
                    target = angle + Math.PI / 4;     // a su izquierda
                } else if (lado < -0.5) {
                    target = angle - Math.PI / 4;     // a su derecha
                }

                // The car turns from the angle it has now to the new one
                car.angleFrom = car.angle;
                let diferencia = target - car.angle;
                // Take the short turn (90 degrees instead of 270)
                while (diferencia > Math.PI) {
                    diferencia = diferencia - 2 * Math.PI;
                }
                while (diferencia < -Math.PI) {
                    diferencia = diferencia + 2 * Math.PI;
                }
                car.angleTo = car.angle + diferencia;
            }
        }

        // Cars that are no longer in the simulation reached their destination
        for (const id of [...vehicles.keys()]) {
            if (!seen.has(id)) {
                vehicles.delete(id);
            }
        }

        this.sinceUpdate = 0;
    }

    /*
     * Draws every car with transformation matrices:
     * Car   = T(position) * Ry(direction) * S(scale)
     * Wheel = Car * T(offset) * Ry(+-90) * S(size)
     * The wheels are children of the car: they move and turn with it.
     */
    renderCars(viewProjectionMatrix: Mat4, deltaTime: number): void {
        this.sinceUpdate += deltaTime;
        // Fraction of the way between the previous and the current step
        const t = Math.min(1, this.sinceUpdate / this.animDuration);

        // Cars and trucks are drawn the same way, only their size changes
        for (const car of [...this.cars.values(), ...this.trucks.values()]) {
            // Linear interpolation of the position
            const x = car.from[0] + (car.to[0] - car.from[0]) * t;
            const z = car.from[1] + (car.to[1] - car.from[1]) * t;
            car.current = [x, z];
            car.angle = car.angleFrom + (car.angleTo - car.angleFrom) * t;

            // Matrix of the car
            let carMatrix: Mat4 = M4.identity();
            const s = car.type.scale;
            carMatrix = M4.multiply(M4.scale(V3.create(s, s, s)), carMatrix);
            carMatrix = M4.multiply(M4.rotationY(car.angle), carMatrix);
            carMatrix = M4.multiply(M4.translation(V3.create(x, 0, z)), carMatrix);
            this.drawWithMatrix(car.body, carMatrix, viewProjectionMatrix);

            // Matrix of each wheel, relative to the car
            car.wheels.forEach((wheelName, i) => {
                const offset = car.type.wheelOffsets[i];
                // The rim looks outwards: wheels on the other side are turned around
                const turn = offset[2] > 0 ? -Math.PI / 2 : Math.PI / 2;
                let wheelMatrix: Mat4 = M4.scale(V3.create(...car.type.wheelSize));
                wheelMatrix = M4.multiply(M4.rotationY(turn), wheelMatrix);
                wheelMatrix = M4.multiply(M4.translation(V3.create(...offset)), wheelMatrix);
                wheelMatrix = M4.multiply(carMatrix, wheelMatrix);
                this.drawWithMatrix(wheelName, wheelMatrix, viewProjectionMatrix);
            });
        }
    }

    /*
    * Cambia las luces y el cielo según la hora.
    * Busca los dos momentos del día entre los que está la hora y los mezcla.
    */
    updateTimeOfDay(deltaTime: number): void {
        // La hora avanza sola; al llegar a 24 vuelve a empezar en 0
        if (this.settings.dayCycle) {
            this.settings.hour += deltaTime / 1000 * this.settings.hoursPerSecond;
            if (this.settings.hour >= 24) {
                this.settings.hour = this.settings.hour - 24;
            }
        }
        const hora = this.settings.hour;

        // Buscar el momento de antes y el de después de la hora
        let i = 0;
        while (MOMENTOS_DIA[i + 1].hora < hora) {
            i++;
        }
        const antes = MOMENTOS_DIA[i];
        const despues = MOMENTOS_DIA[i + 1];
        // Qué tan cerca estamos del siguiente momento (0 = en "antes", 1 = en "despues")
        const t = (hora - antes.hora) / (despues.hora - antes.hora);

        // Mezclar los colores de los dos momentos
        const sol = this.getLight('sun');
        sol.ambient = mezclar(antes.ambiente, despues.ambiente, t);
        sol.diffuse = mezclar(antes.sol, despues.sol, t);
        sol.specular = [sol.diffuse[0] * 0.3, sol.diffuse[1] * 0.3, sol.diffuse[2] * 0.3, 1.0];
        this.skyColor = mezclar(antes.cielo, despues.cielo, t);

        // El sol se mueve en un arco: sale a las 6, está arriba a las 12 y se mete a las 18
        const angulo = (hora - 6) / 12 * Math.PI;
        sol.position.x = this.width / 2 + Math.cos(angulo) * 40;
        sol.position.y = Math.sin(angulo) * 40;
        sol.position.z = this.height / 2;
    }

    // Function to do the actual display of the scene
    async render(deltaTime: number): Promise<void> {
        const { gl } = this;

        this.updateTimeOfDay(deltaTime);

        gl.clearColor(this.skyColor[0], this.skyColor[1], this.skyColor[2], 1);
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
            ...this.trafficLightUniforms(),
        };
        for (const [_name, program] of this.programs) {
            gl.useProgram(program.program);
            twgl.setUniforms(program, globalUniforms);
        }

        for (const cityObject of this.city) {
            this.prepareObject(cityObject, viewProjectionMatrix);
        }
        this.renderCars(viewProjectionMatrix, deltaTime);
        this.renderBulbs(viewProjectionMatrix);

        // Si se presionó Reiniciar y no hay un paso en curso, se reinicia
        if (this.pedirReinicio && !this.updating) {
            this.pedirReinicio = false;
            this.updating = true;
            this.restart().finally(() => { this.updating = false; });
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
            // First ask the server for cars and trucks, then update both at once.
            // If we updated the cars and then waited for the trucks, the trucks
            // would be drawn one step behind for a moment (they jump back).
            const carsInfo = await getCars();
            const trucksInfo = await getTrucks();
            this.updateCars(carsInfo);
            this.updateCars(trucksInfo, this.trucks, TRUCK_TYPE);
            // Cuánto tiempo pasó desde la última vez que llegaron posiciones nuevas de los carros
            // Si el servidor tarda mas que el slider, la animacion dura mas
            // y los carros no se quedan parados esperando.
            const ahora = performance.now();
            if (this.lastUpdate > 0) {
                const real = ahora - this.lastUpdate;
                this.animDuration = Math.min(Math.max(real, this.settings.updateDelay) * 1.2, 2000);
            }
            this.lastUpdate = ahora;
            for (const light of await getTrafficLights()) {
                this.trafficLights.set(light.id, light);
            }
            const stats = await getStats();
            if (this.statsElement) {
                this.statsElement.textContent =
                    `Step ${stats.step} · Circulando: ${stats.cars} · Generados: ${stats.spawned}` +
                    ` · Llegaron: ${stats.arrived}` + (stats.running ? '' : ' · Simulación terminada');
            }
        } catch (error) {
            console.log(error);
        }
    }

    /*
    * Crea el modelo otra vez con los camiones de los sliders.
    * La ciudad es la misma, solo empiezan de nuevo los carros y camiones.
    */
    async restart(): Promise<void> {
        const trucks = [this.settings.route0, this.settings.route1, this.settings.route2];
        await initTrafficModel(trucks);
        this.cars.clear();
        this.trucks.clear();
        this.updateCars(await getCars());
        this.updateCars(await getTrucks(), this.trucks, TRUCK_TYPE);
        this.running = true;
        this.elapsed = 0;
        this.lastUpdate = 0;
    }

    // Setup UI controls
    setupUI() {
        const gui = new GUI();

        const simFolder = gui.addFolder('Simulación:');
        simFolder.add(this.settings, 'updateDelay', 50, 2000).name('ms por step');
        simFolder.add(this.settings, 'paused').name('Pausa');

        const truckFolder = gui.addFolder('Camiones por ruta:');
        truckFolder.add(this.settings, 'route0', 0, 20, 1).name('Ruta amarilla');
        truckFolder.add(this.settings, 'route1', 0, 20, 1).name('Ruta verde');
        truckFolder.add(this.settings, 'route2', 0, 20, 1).name('Ruta azul');
        truckFolder.add({ reiniciar: () => { this.pedirReinicio = true; } }, 'reiniciar').name('Reiniciar');

        const timeFolder = gui.addFolder('Ciclo día/noche:');
        timeFolder.add(this.settings, 'hour', 0, 24, 0.1).name('Hora').listen();
        timeFolder.add(this.settings, 'dayCycle').name('Ciclo automático');
        timeFolder.add(this.settings, 'hoursPerSecond', 0.1, 4).name('Horas por segundo');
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
    scene.updateCars(await getCars());
    scene.updateCars(await getTrucks(), scene.trucks, TRUCK_TYPE);

    scene.setupUI();
    scene.draw(0);

    return 0;
}

main()