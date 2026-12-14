from setuptools import find_packages, setup

setup(
    name="egid_core",
    version="0.1.0",
    description="EGID industrial development platform application for Frappe Framework",
    author="EGID",
    packages=find_packages(),
    zip_safe=False,
    include_package_data=True,
    install_requires=["pyproj>=3.6,<4"],
)
