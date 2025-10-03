# -*- coding: utf-8 -*-
#
# Anki Add-on: Create Filtered Deck From Tag in Editor
#
# License: GNU AGPL, version 3 or later; http://www.gnu.org/licenses/agpl.html
#
# Adds a button to the editor to create/update a filtered deck named '[Review now]'.
# After the deck is created, it minimizes the editor, brings Anki to the foreground,
# and automatically starts the review session.
# Compatible with Anki 24.04+
#

from aqt import mw
from aqt.editor import Editor
from aqt.utils import showInfo, tooltip
from aqt.qt import *
from aqt import gui_hooks

# Required imports
from anki.decks import FilteredDeckConfig

# --- Configuration ---
DECK_NAME = "[Review now]"

DEFAULT_SEARCH_TERMS = {
    "limit": 9999,
    "order": 6,          # 6 = Order Added
    "reschedule": True,
}

# --- Tag Selection Dialog ---
class TagSelectionDialog(QDialog):
    """A simple dialog to select one or more tags from a list."""
    def __init__(self, tags, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Select Tag(s) for Filtered Deck")
        self.setMinimumWidth(350)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("This note has multiple tags. Please select which one(s) to study:"))

        self.list_widget = QListWidget()
        self.list_widget.addItems(tags)
        self.list_widget.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        if tags:
            self.list_widget.setCurrentRow(0)
        layout.addWidget(self.list_widget)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
        
        self.selected_tags = []

    def accept(self):
        self.selected_tags = [item.text() for item in self.list_widget.selectedItems()]
        super().accept()

# --- Main Logic ---
def run_deck_creation_logic(selected_tags: list[str], editor: Editor):
    """The core logic to build the filtered deck, minimize the editor, and start the review."""
    if not selected_tags:
        tooltip("No tags were selected.")
        return

    search_query = " OR ".join([f'tag:"{tag}"' for tag in selected_tags])

    try:
        # --- THIS IS THE CHANGE ---
        # 1. Minimize the editor window instead of closing it.
        #    This works for the Add, Edit Current, and Browser windows.
        if editor.parentWindow != mw:
            editor.parentWindow.showMinimized()

        # 2. Build the deck
        deck_id = mw.col.decks.id_for_name(DECK_NAME)
        if deck_id:
            mw.col.sched.empty_filtered_deck(deck_id)
        else:
            deck_id = 0

        deck_info = mw.col.sched.get_or_create_filtered_deck(deck_id)
        deck_info.name = DECK_NAME
        config = deck_info.config
        config.reschedule = DEFAULT_SEARCH_TERMS["reschedule"]
        del config.search_terms[:]
        search_term_object = FilteredDeckConfig.SearchTerm(
            search=search_query,
            limit=DEFAULT_SEARCH_TERMS["limit"],
            order=DEFAULT_SEARCH_TERMS["order"],
        )
        config.search_terms.append(search_term_object)
        op_changes = mw.col.sched.add_or_update_filtered_deck(deck_info)
        new_deck_id = op_changes.id
        
        # 3. Select the deck and reset the main window UI
        mw.col.decks.select(new_deck_id)
        mw.reset()
        
        # 4. Bring the main Anki window to the foreground and activate it.
        mw.activateWindow()
        
        # 5. Switch to the reviewer to start the study session.
        mw.moveToState("review")

    except Exception as e:
        showInfo(f"An error occurred while managing the filtered deck: {e}")

def prompt_and_create_deck(editor: Editor):
    """
    Main function triggered by the button. Decides whether to show the dialog.
    """
    def on_note_saved():
        if not editor.note:
            showInfo("Could not find the current note.")
            return

        tags = editor.note.tags
        if not tags:
            tooltip("No tags found in the tags field.")
            return

        if len(tags) > 1:
            dialog = TagSelectionDialog(tags, parent=editor.parentWindow)
            if dialog.exec():
                run_deck_creation_logic(dialog.selected_tags, editor)
        else:
            run_deck_creation_logic(tags, editor)

    editor.saveNow(on_note_saved)

def add_my_button(buttons: list[str], editor: Editor):
    """Adds a new button to the editor's toolbar."""
    btn_html = editor.addButton(
        icon="mdi-filter-variant",
        cmd="create_filtered_deck_now",
        func=prompt_and_create_deck,
        tip=f"Update '{DECK_NAME}' deck from current tag(s) and start review (Ctrl+Alt+F)",
        keys="Ctrl+Alt+F",
    )
    buttons.append(btn_html)

# Register the hook
gui_hooks.editor_did_init_buttons.append(add_my_button)