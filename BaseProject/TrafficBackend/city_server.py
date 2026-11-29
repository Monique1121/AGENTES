# TC2008B. Sistemas Multiagentes y Gráficas Computacionales
# Python flask server to interact with webGL.
# Octavio Navarro. 2024

import os
from flask import Flask, request, jsonify
from flask_cors import CORS, cross_origin
from traffic_base.agent import *
from traffic_base.model import CityModel

# Size of the board:
number_agents = 10
width = 28
height = 28
cityModel = None
currentStep = 0

# This application will be used to interact with WebGL
app = Flask("Traffic example")
cors = CORS(app, origins=["http://localhost"])


# This route will be used to send the parameters of the simulation to the server.
# The servers expects a POST request with the parameters in a.json.
@app.route("/init", methods=["GET", "POST"])
@cross_origin()
def initModel():
    global currentStep, cityModel, number_agents, width, height

    if request.method == "POST":
        try:
            number_agents = int(request.json.get("NAgents"))
            width = int(request.json.get("width"))
            height = int(request.json.get("height"))
            currentStep = 0

        except Exception as e:
            print(e)
            return jsonify({"message": "Error initializing the model"}), 500

    print(f"Model parameters:{number_agents, width, height}")

    # Create the model. The size of the city comes from the map file.
    cityModel = CityModel(number_agents)
    width, height = cityModel.width, cityModel.height

    # Return a message to saying that the model was created successfully
    return jsonify(
        {
            "message": f"Parameters recieved, model initiated.\nSize: {width}x{height}",
            "width": width,
            "height": height,
        }
    )


# This route will be used to get the positions of the agents
@app.route("/getAgents", methods=["GET"])
@cross_origin()
def getAgents():
    global cityModel

    if request.method == "GET":
        # Get the positions of the agents and return them to WebGL in JSON.json.t.
        # Note that the positions are sent as a list of dictionaries, where each dictionary has the id and position of an agent.
        # The y coordinate is set to 1, since the agents are in a 3D world. The z coordinate corresponds to the row (y coordinate) of the grid in mesa.
        try:
            agentCells = cityModel.grid.all_cells.select(
                lambda cell: any(isinstance(obj, Car) for obj in cell.agents)
            ).cells
            # print(f"CELLS: {agentCells}")

            agents = [
                (cell.coordinate, agent)
                for cell in agentCells
                for agent in cell.agents
                if isinstance(agent, Car)
            ]
            # print(f"AGENTS: {agents}")

            agentPositions = [
                {
                    "id": str(a.unique_id),
                    "x": coordinate[0],
                    "y": 1,
                    "z": coordinate[1],
                    "direction": a.direction,
                }
                for (coordinate, a) in agents
            ]
            # print(f"AGENT POSITIONS: {agentPositions}")

            return jsonify({"positions": agentPositions})
        except Exception as e:
            print(e)
            return jsonify({"message": "Error with the agent positions"}), 500


# This route will be used to get the positions of the obstacles
@app.route("/getObstacles", methods=["GET"])
@cross_origin()
def getObstacles():
    global cityModel

    if request.method == "GET":
        try:
            # Get the positions of the obstacles and return them to WebGL in JSON.json.t.
            # Same as before, the positions are sent as a list of dictionaries, where each dictionary has the id and position of an obstacle.

            obstacleCells = cityModel.grid.all_cells.select(
                lambda cell: any(isinstance(obj, Obstacle) for obj in cell.agents)
            )
            # print(f"CELLS: {agentCells}")

            agents = [
                (cell.coordinate, agent)
                for cell in obstacleCells
                for agent in cell.agents
                if isinstance(agent, Obstacle)
            ]
            # print(f"AGENTS: {agents}")

            obstaclePositions = [
                {"id": str(a.unique_id), "x": coordinate[0], "y": 1, "z": coordinate[1]}
                for (coordinate, a) in agents
            ]
            # print(f"OBSTACLE POSITIONS: {obstaclePositions}")

            return jsonify({"positions": obstaclePositions})
        except Exception as e:
            print(e)
            return jsonify({"message": "Error with obstacle positions"}), 500


def fixedAgentsInfo(klass, extra=None):
    """Returns a list with the id and position of every agent of the given
    class. extra(agent) can add more fields (direction, state, ...)."""
    info = []
    for agent in cityModel.agents_by_type.get(klass, []):
        x, z = agent.cell.coordinate
        data = {"id": str(agent.unique_id), "x": x, "y": 1, "z": z}
        if extra:
            data.update(extra(agent))
        info.append(data)
    return info


# This route will be used to get the roads and their direction
@app.route("/getRoads", methods=["GET"])
@cross_origin()
def getRoads():
    try:
        return jsonify({"positions": fixedAgentsInfo(Road, lambda a: {"direction": a.direction})})
    except Exception as e:
        print(e)
        return jsonify({"message": "Error with road positions"}), 500


# This route will be used to get the traffic lights, their direction and state (True = green)
@app.route("/getTrafficLights", methods=["GET"])
@cross_origin()
def getTrafficLights():
    try:
        return jsonify(
            {
                "positions": fixedAgentsInfo(
                    Traffic_Light,
                    lambda a: {"direction": a.direction, "state": a.state},
                )
            }
        )
    except Exception as e:
        print(e)
        return jsonify({"message": "Error with traffic light positions"}), 500


# This route will be used to get the destinations
@app.route("/getDestinations", methods=["GET"])
@cross_origin()
def getDestinations():
    try:
        return jsonify({"positions": fixedAgentsInfo(Destination)})
    except Exception as e:
        print(e)
        return jsonify({"message": "Error with destination positions"}), 500


# This route will be used to get the statistics of the simulation
@app.route("/getStats", methods=["GET"])
@cross_origin()
def getStats():
    return jsonify(
        {
            "step": currentStep,
            "running": cityModel.running,
            "cars": len(cityModel.cars),
            "spawned": cityModel.cars_spawned,
            "arrived": cityModel.cars_arrived,
            "width": cityModel.width,
            "height": cityModel.height,
        }
    )


# This route will be used to update the model
@app.route("/update", methods=["GET"])
@cross_origin()
def updateModel():
    global currentStep, cityModel
    if request.method == "GET":
        try:
            # Update the model and return a message to WebGL saying that the model was updated successfully
            # When no more cars can be added the simulation stops
            if cityModel.running:
                cityModel.step()
                currentStep += 1
            return jsonify(
                {
                    "message": f"Model updated to step {currentStep}.",
                    "currentStep": currentStep,
                    "running": cityModel.running,
                }
            )
        except Exception as e:
            print(e)
            return jsonify({"message": "Error during step."}), 500


if __name__ == "__main__":
    # Run the flask server in port 8585
    host = os.environ.get("FLASK_HOST", "localhost")
    port = int(os.environ.get("FLASK_PORT", "8585"))
    debug = os.environ.get("FLASK_DEBUG", "true").lower() in ("1", "true", "yes")
    app.run(host=host, port=port, debug=debug)
