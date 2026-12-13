PHARMADESK - COMPLETE UPDATED WINDOWS PROJECT

This package includes the updated source code and the Windows build/installer files.

FEATURES INCLUDED IN THIS UPDATE
1. Stock page displays all medicines/items in a table.
2. Each stock row displays purchase price and sale price.
3. Sale price can be edited and saved directly from the Stock page.
4. The Sale page uses the saved Sale Price from the database, not Purchase Price.
5. Each stock row has a Delete action. Products linked to sales or purchases are protected from deletion so transaction history is preserved.
6. Existing desktop packaging configuration, app icon, logo, templates, and static files are included.

REQUIREMENTS
- Windows 10 or Windows 11, 64-bit
- Python 3.10+ installed on the development PC for building
- Internet connection during the first build so Python packages can be installed
- Inno Setup 6 or 7 to create the installer

BUILD THE DESKTOP APPLICATION
1. Extract the entire PharmaDesk_Complete folder.
2. Open the folder.
3. Double-click build_windows.bat.
4. Wait for the build to finish. The executable will be created at dist\PharmaDesk.exe.

CREATE THE WINDOWS INSTALLER
1. Open PharmaDesk.iss in Inno Setup Compiler.
2. Click Compile.
3. The installer will be created in the installer folder as PharmaDesk-Setup.exe.

INSTALL
Run installer\PharmaDesk-Setup.exe on the target Windows PC.

DATABASE
The application creates its SQLite database on first launch in the current Windows user's LocalAppData\PharmaDesk folder. Each Windows user/PC has its own local database. Back up that database before replacing an existing installation if the data matters.

NOTES
- Do not copy only app.py; keep the complete folder structure when building.
- The target PC does not need Python or Microsoft Access installed when using the generated installer.
- If a product has existing sale or purchase records, deletion is blocked to preserve invoice history. Such products should be marked inactive or retained rather than deleting historical transaction references.


UPDATE 1.1.0
- Invoice export now provides Save as PDF and Save as Image (PNG).
- Invoice print/export layout is formatted for portrait A4 to better match the supplied reference invoice.
- Sale and Purchase item-entry numeric fields that previously started at 0 now start blank. Calculations still treat blank values as zero.
- PyMuPDF is included to render invoice PDF pages as PNG images.

To rebuild:
1. Run build_windows.bat.
2. Open PharmaDesk.iss in Inno Setup Compiler.
3. Compile the installer.
