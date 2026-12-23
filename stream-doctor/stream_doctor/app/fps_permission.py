"""Asks before your account gets the permission that game fps needs, and takes it back on request."""

from PySide6.QtWidgets import QMessageBox

from stream_doctor.sources import permission

TITLE = "Stream Doctor"
QUESTION = "Let Stream Doctor measure your game's fps?"
EXPLANATION = """\
Windows only lets administrators and the group “Performance Log Users” follow the frames a game draws. \
If you agree, Windows asks for administrator approval, and then PowerShell adds {name} to that group.

It works once you have signed out of Windows and in again. Other programs you start get the same permission.

You can take it back at any time from Stream Doctor's menu."""


def give(window, note):
    """`note(True)` makes the app offer the way back, and `note(False)` ends that."""
    name, sid = permission.account()
    question = QMessageBox(QMessageBox.Icon.Question, TITLE, QUESTION, parent=window)
    question.setInformativeText(EXPLANATION.format(name=name))
    agree = question.addButton("Add me to the group", QMessageBox.ButtonRole.AcceptRole)
    question.addButton(QMessageBox.StandardButton.Cancel)
    question.setDefaultButton(QMessageBox.StandardButton.Cancel)  # pressing Enter by accident changes nothing
    question.exec()
    if question.clickedButton() is not agree:
        return
    note(True)  # before the change, so that the way back can't get lost
    problem = permission.change_membership(True, sid, int(window.winId()))
    if problem and problem != permission.STILL_WORKING:
        note(False)
    if problem:
        hint = "If your account is in the group already, sign out of Windows and in again."
        QMessageBox.warning(window, TITLE, f"{problem}\n\n{hint}")
    else:
        QMessageBox.information(window, TITLE, "Done. Sign out of Windows and in again, then start Stream Doctor.")


def take_back(window, note):
    _name, sid = permission.account()
    problem = permission.change_membership(False, sid, int(window.winId()))
    if problem:
        QMessageBox.warning(window, TITLE, problem)
    else:
        note(False)
        QMessageBox.information(window, TITLE, "Done. The permission ends when you sign out of Windows.")
