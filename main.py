import argparse
from src.utils import ensure_project_dirs


def main():
    parser = argparse.ArgumentParser(description="DocuMind AI document intelligence")
    parser.add_argument("command", nargs="?", choices=["process", "train", "rag-index", "rag-chat"])
    parser.add_argument("--terminal", action="store_true", help="Use legacy terminal interface")
    args = parser.parse_args()
    ensure_project_dirs()
    if args.command == "process":
        from src.pipeline import process_input_folder
        process_input_folder()
    elif args.command == "train":
        from src.classifier import train_classifier
        train_classifier()
    elif args.command == "rag-index":
        from src.rag_engine import index_documents
        print(index_documents())
    elif args.command == "rag-chat":
        from src.rag_engine import chat_loop
        chat_loop()
    elif args.terminal:
        print("The legacy terminal menu has been retired. Use START.bat to launch the GUI.")
    else:
        from app.gui import launch_gui
        launch_gui()


if __name__ == "__main__":
    main()
