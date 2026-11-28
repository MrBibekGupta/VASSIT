
from command_handler import handle_command


if __name__ == "__main__":
    print("VA Assist Command Handler Test")
    print("Try: open YouTube, open Google, open browser,")
    print("     what time is it, or stop VA Assist.")

    running = True

    while running:
        command = input("\nEnter a command: ").strip()
        running = handle_command(command)

    print("Command handler test completed.")
