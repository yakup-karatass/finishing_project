import subprocess

from pathlib import Path

from simulators.ns3.socket_bridge import (
    SocketBridge
)

from simulators.ns3.messages import (
    IPCMessage,
    MessageType,
    InitPayload,
    StepPayload,
    StatePayload
)


def main():

    bridge = SocketBridge(
        timeout_s=10
    )

    process = None

    try:

        port = bridge.start()

        print(
            f"Python server started: {port}"
        )

        ns3_path = (
            Path.home()
            / "tools"
            / "ns-3.47"
        )

        executable = (
            ns3_path
            / "build"
            / "scratch"
            / "ns3.47-manet-ipc-default"
        )

        if not executable.is_file():

            raise FileNotFoundError(
                executable
            )

        process = subprocess.Popen(

            [
                str(executable),
                f"--port={port}"
            ],

            cwd=ns3_path
        )

        address = bridge.accept()

        print(
            f"ns-3 connected: {address}"
        )

        # Initialize simulation

        init_payload = InitPayload(
            duration_s=2.0
        )

        response = bridge.request(

            IPCMessage(

                type=MessageType.INIT,

                payload=(
                    init_payload.model_dump()
                )
            )
        )

        if response.type != MessageType.READY:

            raise RuntimeError(
                "Expected READY message"
            )

        state = StatePayload.model_validate(
            response.payload
        )

        print(
            f"READY: t={state.simulation_time_s}"
        )

        # Step-controlled simulation

        while not state.finished:

            previous_time = (
                state.simulation_time_s
            )

            step = StepPayload(
                delta_time_s=0.1
            )

            response = bridge.request(

                IPCMessage(

                    type=MessageType.STEP,

                    payload=step.model_dump()
                )
            )

            if response.type != MessageType.STATE:

                raise RuntimeError(
                    "Expected STATE message"
                )

            state = StatePayload.model_validate(
                response.payload
            )

            if (
                state.simulation_time_s
                <= previous_time
            ):

                raise RuntimeError(
                    "Simulation time did not advance"
                )

            print(

                f"Time: "
                f"{state.simulation_time_s:.2f} s"

                f" | Events: "
                f"{state.events_processed}"

                f" | Finished: "
                f"{state.finished}"
            )

        # Stop simulation

        response = bridge.request(

            IPCMessage(
                type=MessageType.STOP
            )
        )

        if response.type != MessageType.FINISHED:

            raise RuntimeError(
                "Expected FINISHED message"
            )

        process.wait(timeout=5)

        if process.returncode != 0:

            raise RuntimeError(
                "ns-3 exited with an error"
            )

        print(
            "\nIPC simulation completed successfully"
        )

    finally:

        bridge.close()

        if (
            process is not None
            and process.poll() is None
        ):

            process.terminate()

            try:

                process.wait(timeout=3)

            except subprocess.TimeoutExpired:

                process.kill()

                process.wait()


if __name__ == "__main__":

    main()