from setuptools import find_packages, setup

setup(
    name="egid_core",
    version="0.1.0",
    description="EGID Core — integrated industrial lifecycle platform",
    author="EGID",
    author_email="engineering@egid.example",
    packages=find_packages(),
    include_package_data=True,
    zip_safe=False,
    install_requires=[],
)
