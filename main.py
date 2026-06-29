from services.inbox_monitor import InboxMonitor


def main():

    monitor = InboxMonitor(interval=30)

    monitor.start()


if __name__ == "__main__":
    main()