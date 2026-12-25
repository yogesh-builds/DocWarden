New-Item -Itemtype File `
src\docwarden\file.py   //these both lines combined used to create new file giving the directory

py -m venv .venv
.\.venv\Scripts\Activate.psi  // this is to activate virtual environment

Set-Content file_name "text-to-write"  //this edit the current file or creates a new file if doesn't exist already, and writes the text into the file.






NOTES:
*An __init__.py file marks a folder as a Python package so you can import code from it
*__init__py is a harcoded convention in python. Python looks for the exact file to recognize a folder as python package. 
*